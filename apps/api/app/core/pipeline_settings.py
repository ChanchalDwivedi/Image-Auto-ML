"""Owner-adjustable defaults and safety bounds for the ML pipeline.

Change these values in one place to tune a new collection/training run. Keep
historical analysis targets here so saved projects remain readable after the
current target changes.
"""

# Bounded local end-to-end smoke run target per class. This is large enough for
# separate train, validation, and test groups, but remains below the blueprint's
# proposed dataset scale and must not be represented as production evidence.
TARGET_IMAGES_PER_CLASS = 10
MIN_SUPPORTED_IMAGES_PER_CLASS = 2
MAX_SUPPORTED_IMAGES_PER_CLASS = 10
SUPPORTED_LEGACY_ANALYSIS_TARGETS = {
    "simple": (100, 150),
    "moderate": (150, 250),
    "visually_similar": (250, 500),
}
SUPPORTED_PRIOR_FIXED_TARGETS = (2, 10)

# Collection budgets and dataset quality gates.
MAX_REDIRECTED_DOWNLOADS = 40
MAX_DISCOVERY_REQUESTS = 16
MAX_DISCOVERY_ROUNDS = 2
MAX_PROVIDER_PAGE_SIZE = 20
MAX_PROVIDER_SEARCH_PAGES = 3
DEFAULT_PROVIDER_RATE_LIMIT_COOLDOWN_SECONDS = 5
MIN_PROVIDER_REQUEST_INTERVAL_SECONDS = 1.0
OPENVERSE_REQUEST_INTERVAL_SECONDS = 3.0
MAX_PROVIDER_SLOT_WAIT_SECONDS = 30
MIN_IMAGE_WIDTH = 64
MIN_IMAGE_HEIGHT = 64
MAX_IMAGE_PIXELS = 25_000_000
MAX_IMAGE_DOWNLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_REDIRECTS = 3
IMAGE_FETCH_ATTEMPTS = 3
MAX_IMAGE_RATE_LIMIT_COOLDOWN_SECONDS = 30
PERCEPTUAL_DUPLICATE_DISTANCE = 4
MIN_TARGET_SIMILARITY = 0.18
MIN_CLASS_MARGIN = 0.02
DATASET_SPLIT_SEED = 7
TRAIN_SPLIT_FRACTION = 0.70
VALIDATION_SPLIT_FRACTION = 0.15
TEST_SPLIT_FRACTION = 0.15

# CPU training defaults for each selected architecture.
TRAINING_BATCH_SIZE = 8
TRAINING_MAX_EPOCHS = 10
TRAINING_PATIENCE = 3
TRAINING_LEARNING_RATE = 3e-4
TRAINING_SEED = 42
TRAINING_FREEZE_BACKBONE_EPOCHS = 1
TRAINING_NUM_WORKERS = 0

# Inference benchmark defaults.
BENCHMARK_THREADS = 4
BENCHMARK_WARMUP_COUNT = 2
BENCHMARK_TIMING_COUNT = 5
