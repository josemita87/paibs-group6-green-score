"""Fine-tune the substitution encoder with triplets (pipeline step 7).

Starts from the frozen step-6 encoder (same model and revision) and updates its
weights with a triplet objective:

    anchor   = the original product
    positive = a candidate labelled acceptable for the same original and context
    negative = a candidate labelled unacceptable for the same original and context

Labels are the provisional model-drafted labels of the anchored pairs
(``data/anchored_review_model.json``) and of the 300 sampled pairs
(``data/pairs_review_model.json``); ambiguous pairs are not used. Triplets never
cross partitions: train triplets update weights, validation triplets choose the
margin and the number of epochs, and test triplets are scored once, after that
choice is fixed. The product text is the same as step 6 (name, then ingredients).

Outputs, all committed except the weights:

- ``data/finetuned_report.json``: configuration, the validation grid, the loss of
  every step, and validation and test metrics for the fine-tuned encoder beside
  the frozen encoder, TF-IDF, category rules and a random control on the same
  triplets and pairs;
- ``data/finetuned_embeddings.npy`` and its manifest: int16 unit vectors of every
  eligible group, encoded by the selected model, so the result can be checked and
  used without the weights;
- ``models/finetuned-encoder/`` (ignored by Git): the trained weights.

Training needs ``requirements-model.txt``. ``--verify`` needs neither the encoder
nor the weights: it recomputes every metric from the stored embeddings and the
labels and compares them with the committed report.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import random
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from basket.baselines import Baselines, roc_auc  # noqa: E402
from basket.embeddings import (  # noqa: E402
    SCALE, StoredEmbeddings, encoder_text, ordered, quantize, texts_sha256,
)
from basket.pairs import representatives  # noqa: E402
from scripts.build_pairs import load_inputs  # noqa: E402
from scripts.encode_frozen import MODEL, REVISION, load_embeddings, npy_bytes  # noqa: E402
from scripts.fetch_data import write_atomic  # noqa: E402

LABEL_FILES = (ROOT / 'data/anchored_review_model.json', ROOT / 'data/pairs_review_model.json')
REPORT = ROOT / 'data/finetuned_report.json'
EMBEDDINGS = ROOT / 'data/finetuned_embeddings.npy'
MANIFEST = ROOT / 'data/finetuned_embeddings_manifest.json'
WEIGHTS = ROOT / 'models/finetuned-encoder'
VERSION = 'finetuned-encoder-v1'

SEED = 20261216
MARGINS = (0.1, 0.3, 0.5)
MAX_EPOCHS = 4
BATCH_SIZE = 16
LEARNING_RATE = 2e-5
DIGITS = 4
COMPARED = ('finetuned_encoder', 'frozen_encoder', 'tfidf_char', 'category_rules', 'random_control')


# --------------------------------------------------------------------------- data

def decision(task) -> str:
    chosen = [choice for annotation in task['annotations'] if not annotation['was_cancelled']
              for result in annotation['result'] if result['from_name'] == 'decision'
              for choice in result['value']['choices']]
    if len(chosen) != 1:
        raise SystemExit(f"{task['data']['pair_id']}: expected exactly one decision")
    return chosen[0]


def labelled_pairs():
    """Every labelled pair as (partition, original id, candidate id, context, label)."""
    pairs, seen = [], set()
    for path in LABEL_FILES:
        for task in json.loads(path.read_text()):
            data = task['data']
            key = (data['original_group_id'], data['candidate_group_id'], data['context'])
            if key in seen:
                continue
            seen.add(key)
            pairs.append((data['partition'], data['original_group_id'], data['candidate_group_id'],
                          data['context'], decision(task)))
    return pairs


def triplets(pairs, partition):
    """(anchor, positive, negative) for every acceptable x unacceptable of one original."""
    grouped = defaultdict(lambda: defaultdict(list))
    for part, original, candidate, context, label in pairs:
        if part == partition:
            grouped[(original, context)][label].append(candidate)
    found = []
    for (original, _), labels in sorted(grouped.items()):
        for positive in sorted(labels['acceptable']):
            for negative in sorted(labels['unacceptable']):
                found.append((original, positive, negative))
    return found


# --------------------------------------------------------------------------- metrics

def metrics(score, pairs, partition):
    """Triplet accuracy and acceptable-over-unacceptable AUC of a pair scorer."""
    chosen = triplets(pairs, partition)
    wins = [score(a, p) > score(a, n) for a, p, n in chosen]
    accepted = [score(o, c) for part, o, c, _, label in pairs if part == partition and label == 'acceptable']
    rejected = [score(o, c) for part, o, c, _, label in pairs if part == partition and label == 'unacceptable']
    return {'triplets': len(chosen), 'triplet_accuracy': round(sum(wins) / len(wins), DIGITS),
            'pairs_acceptable': len(accepted), 'pairs_unacceptable': len(rejected),
            'auc_acceptable_over_unacceptable': roc_auc(accepted, rejected)}


def cosine_of(vectors, row_of):
    def score(first, second):
        return float(vectors[row_of[first]] @ vectors[row_of[second]])
    return score


def comparison(pairs, partition, products, frozen, finetuned, train_ids):
    baselines = Baselines(products, train_ids, seed='finetuned-encoder-v1', embeddings=frozen)
    scorers = {
        'finetuned_encoder': finetuned.cosine,
        'frozen_encoder': frozen.cosine,
        'tfidf_char': lambda a, b: baselines.score('tfidf_char', a, b),
        'category_rules': lambda a, b: baselines.score('category_rules', a, b),
        'random_control': lambda a, b: baselines.score('random_control', a, b),
    }
    return {name: metrics(scorers[name], pairs, partition) for name in COMPARED}


# --------------------------------------------------------------------------- training

def seed_everything(seed):
    import torch
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL, revision=REVISION, device='cpu')


def embed(model, texts, grad):
    import torch
    features = model.tokenize(texts)
    with torch.set_grad_enabled(grad):
        output = model(features)['sentence_embedding']
    return torch.nn.functional.normalize(output, dim=1)


def encode_all(model, products):
    import torch
    model.eval()
    texts = [encoder_text(row) for _, row in ordered(products)]
    chunks = []
    with torch.no_grad():
        for start in range(0, len(texts), 64):
            chunks.append(embed(model, texts[start:start + 64], grad=False).numpy())
    return np.concatenate(chunks)


def train(products, train_triplets, margin, epochs, on_epoch=None):
    """Train from the base weights; call ``on_epoch(epoch, model)`` after each epoch."""
    import torch
    seed_everything(SEED)
    model = load_model()
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE)
    text = {gid: encoder_text(products[gid]) for triplet in train_triplets for gid in triplet}
    order = random.Random(SEED)
    losses = []
    for epoch in range(1, epochs + 1):
        model.train()
        batch_order = list(train_triplets)
        order.shuffle(batch_order)
        for start in range(0, len(batch_order), BATCH_SIZE):
            batch = batch_order[start:start + BATCH_SIZE]
            anchors = embed(model, [text[a] for a, _, _ in batch], grad=True)
            positives = embed(model, [text[p] for _, p, _ in batch], grad=True)
            negatives = embed(model, [text[n] for _, _, n in batch], grad=True)
            # Cosine distance d = 1 - cos; loss = max(0, d(a,p) - d(a,n) + margin).
            d_pos = 1 - (anchors * positives).sum(dim=1)
            d_neg = 1 - (anchors * negatives).sum(dim=1)
            loss = torch.clamp(d_pos - d_neg + margin, min=0).mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append({'epoch': epoch, 'step': len(losses) + 1, 'loss': round(float(loss), 6)})
        if on_epoch:
            on_epoch(epoch, model)
    return model, losses


# --------------------------------------------------------------------------- run

def build(products, digest, partitions, pairs, frozen):
    import sentence_transformers
    import torch
    import transformers

    train_ids = [gid for unit in partitions['units'] if unit['partition'] == 'train'
                 for gid in unit['group_ids'] if gid in products]
    train_triplets = triplets(pairs, 'train')
    row_of = {gid: index for index, (gid, _) in enumerate(ordered(products))}

    grid = []
    for margin in MARGINS:
        def record(epoch, model, margin=margin):
            vectors = encode_all(model, products)
            result = metrics(cosine_of(vectors, row_of), pairs, 'validation')
            grid.append({'margin': margin, 'epochs': epoch, **result})
            print(f'  margin {margin} epoch {epoch}: validation triplet accuracy '
                  f'{result["triplet_accuracy"]}, AUC {result["auc_acceptable_over_unacceptable"]}')
        train(products, train_triplets, margin, MAX_EPOCHS, record)
    best = max(grid, key=lambda g: (g['triplet_accuracy'], g['auc_acceptable_over_unacceptable'],
                                    -g['epochs'], -g['margin']))
    print(f'Selected margin {best["margin"]}, {best["epochs"]} epochs on validation')
    model, losses = train(products, train_triplets, best['margin'], best['epochs'])
    vectors = encode_all(model, products)
    matrix = quantize(vectors)
    WEIGHTS.mkdir(parents=True, exist_ok=True)
    model.save(str(WEIGHTS))
    finetuned = StoredEmbeddings(products, matrix)
    payload = npy_bytes(matrix)
    manifest = {
        'version': VERSION, 'file': EMBEDDINGS.name,
        'file_sha256': hashlib.sha256(payload).hexdigest(),
        'base_model': MODEL, 'base_model_revision': REVISION, 'weights_updated': True,
        'rows': int(matrix.shape[0]), 'dimension': int(matrix.shape[1]), 'dtype': 'int16',
        'scale': SCALE, 'row_order': 'eligible groups by lowest eligible barcode',
        'catalog_content_sha256': digest, 'texts_sha256': texts_sha256(products),
    }
    report = {
        'version': VERSION,
        'base_model': MODEL, 'base_model_revision': REVISION, 'device': 'cpu', 'seed': SEED,
        'libraries': {'sentence-transformers': sentence_transformers.__version__,
                      'transformers': transformers.__version__, 'torch': torch.__version__},
        'catalog_content_sha256': digest, 'partitions_version': partitions.get('version'),
        'label_source': ('provisional model-drafted labels, not human review: '
                         + ', '.join(str(p.relative_to(ROOT)) for p in LABEL_FILES)),
        'text': 'cleaned name, a period, then the ingredient text (as step 6)',
        'objective': 'triplet loss on cosine distance, max(0, d(a,p) - d(a,n) + margin)',
        'optimizer': {'name': 'AdamW', 'learning_rate': LEARNING_RATE, 'batch_size': BATCH_SIZE},
        'triplets': {part: len(triplets(pairs, part)) for part in ('train', 'validation', 'test')},
        'selection_rule': ('highest validation triplet accuracy, then validation AUC, then fewer '
                           'epochs, then smaller margin; test was not read during selection'),
        'validation_grid': grid,
        'selected': {'margin': best['margin'], 'epochs': best['epochs']},
        'training_loss': losses,
        'validation': comparison(pairs, 'validation', products, frozen, finetuned, train_ids),
        'test': comparison(pairs, 'test', products, frozen, finetuned, train_ids),
        'weights': f'{WEIGHTS.relative_to(ROOT)}/ (not committed; rebuild with this script)',
        'warning': ('Every label, in training and in evaluation, is a provisional model draft. '
                    'These numbers measure agreement with that draft, not with people, and the '
                    'test set holds a few dozen pairs from 24 originals.'),
    }
    return report, manifest, payload


def verify(products, pairs, frozen, partitions):
    report = json.loads(REPORT.read_text())
    manifest = json.loads(MANIFEST.read_text())
    payload = EMBEDDINGS.read_bytes()
    if hashlib.sha256(payload).hexdigest() != manifest['file_sha256']:
        raise SystemExit('Fine-tuned embeddings differ from their manifest')
    if manifest['texts_sha256'] != texts_sha256(products):
        raise SystemExit('Fine-tuned embeddings were encoded from different catalog texts')
    finetuned = StoredEmbeddings(products, np.load(EMBEDDINGS, allow_pickle=False))
    train_ids = [gid for unit in partitions['units'] if unit['partition'] == 'train'
                 for gid in unit['group_ids'] if gid in products]
    for part in ('validation', 'test'):
        if comparison(pairs, part, products, frozen, finetuned, train_ids) != report[part]:
            raise SystemExit(f'{part} metrics differ from the committed report')
    print('Fine-tuned embeddings match their manifest; validation and test metrics reproduce')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='Recompute metrics, no encoder')
    args = parser.parse_args()
    rows, digest, partitions = load_inputs()
    products = representatives(rows)
    frozen = load_embeddings(products, digest)
    pairs = labelled_pairs()
    if args.verify:
        verify(products, pairs, frozen, partitions)
        return
    report, manifest, payload = build(products, digest, partitions, pairs, frozen)
    write_atomic(EMBEDDINGS, payload)
    write_atomic(MANIFEST, (json.dumps(manifest, indent=2) + '\n').encode())
    write_atomic(REPORT, (json.dumps(report, ensure_ascii=False, indent=1) + '\n').encode())
    for part in ('validation', 'test'):
        for name in COMPARED:
            m = report[part][name]
            print(f'{part:10s} {name:18s} triplet acc {m["triplet_accuracy"]:.4f}  '
                  f'AUC {m["auc_acceptable_over_unacceptable"]:.4f}')


if __name__ == '__main__':
    main()
