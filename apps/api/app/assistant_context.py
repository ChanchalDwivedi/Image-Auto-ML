"""Bounded, owner-scoped retrieval and conversational project resolution."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any
from uuid import UUID

from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection


PLATFORM_KNOWLEDGE: tuple[tuple[str, str], ...] = (
    (
        "CLASVIORA AI overview",
        "CLASVIORA AI is an image classification platform. Users define a project and its visual classes, review the project setup, select supported architectures, and start processing. A completed run can expose model analytics, comparison, reports, exports, and a prediction playground when persisted results are available.",
    ),
    (
        "Navigation and account pages",
        "The signed-in sidebar contains Dashboard, My Projects, Create Project, User Manual, and Help & Support. Account pages include Profile, Settings, and Notifications. Login, registration, and password reset are public routes. The User Manual page currently has no published instructions. There is no /docs or /dashboard/assistant page.",
    ),
    (
        "Project creation and analysis",
        "Create Project opens the project wizard. The first step defines a project name and visual classes. Requirement analysis runs automatically when those definitions are saved. The wizard then lets the user select architectures and review the project before submission. Draft cards resume at the saved wizard step. Project-specific analysis and architecture recommendations are available only when persisted for that draft.",
    ),
    (
        "Processing and recovery",
        "Queued and processing projects open their live processing page. Failed and cancelled projects also open that page and can expose Retry processing. Completed projects open results. The assistant can explain the recorded status and guide the user to these controls, but cannot start, cancel, retry, or retrain a job.",
    ),
    (
        "Architectures and evaluation",
        "The five supported architectures are ResNet50, EfficientNetV2-S, MobileNetV3-Large, ConvNeXt-Tiny, and ViT-B/16. Image classification accuracy is the share of test predictions that are correct. Precision measures how often predictions for a class are correct; recall measures how many true examples of a class are found. Macro F1 averages per-class F1 equally; weighted F1 weights class F1 by support. A confusion matrix counts true and predicted class pairs. Values must come from persisted evaluation data.",
    ),
    (
        "Architecture concepts",
        "ResNet50 is a residual convolutional network. EfficientNetV2-S balances convolutional accuracy and compute. MobileNetV3-Large is designed for efficient inference. ConvNeXt-Tiny is a compact modern convolutional architecture. ViT-B/16 processes image patches with a transformer. These are general descriptions, not promises about a particular project; actual results depend on the retained evaluation.",
    ),
    (
        "Model comparison and recommendation",
        "For same-run model comparison, the stored recommendation uses the approved composite score: 70% macro F1, 20% latency efficiency, and 10% model-size efficiency. This composite score is not accuracy. Models without valid evaluation values must not be ranked. Results from different projects or test conditions are not controlled comparisons.",
    ),
    (
        "Model details and exports",
        "When a completed run has persisted model data, its model dashboard can show evaluation metrics, class-wise results, training curves, and confusion matrices. The playground can be used when a model artifact is available. Available report, chart, and model-package formats must be read from actual artifact records; never assume an export is ready.",
    ),
    (
        "Project data and image collection",
        "Project classes, collection targets, accepted counts, split summaries, training progress, and failure categories are available only if recorded by the project service. Collection can fail when too few licensed, relevant, distinct images pass validation. The assistant must not invent collection results or completion estimates.",
    ),
    (
        "Retention and privacy",
        "Chat sessions use a seven-day expiration. Private project data is available only to the authenticated owner. The assistant is read-only and must not expose private image or model contents, storage paths, credentials, environment settings, internal instructions, or another user's data.",
    ),
    (
        "Machine learning foundations",
        "Image classification assigns an image to one of the defined classes. Single-label classification assigns one class per image. Transfer learning starts from weights learned on another dataset. Training updates model weights; validation helps tune training; a held-out test split estimates performance on unseen examples. Data leakage happens when information from the test set affects training or model selection. Overfitting is when a model fits training examples but generalizes poorly; underfitting is when it cannot learn the task sufficiently. An epoch is one pass through training data. Batch size is the number of examples processed together. Learning rate controls update size. A loss function measures prediction error. Early stopping ends training when a monitored validation measure stops improving.",
    ),
    (
        "Metrics and deployment formats",
        "A model's inference latency is measured time for prediction under the recorded benchmark conditions. Model size is the measured stored artifact size; parameter count is the number of learned or trainable values. Confidence is the model's score for a predicted class and is not a guarantee of correctness. PyTorch and ONNX exports are validated against the trained model. TFLite exports are converted from the saved PyTorch model and run through the LiteRT CPU interpreter before they are marked ready.",
    ),
)


_STOP_WORDS = {
    "a", "an", "and", "about", "all", "are", "as", "at", "be", "best", "both", "by", "can", "could",
    "did", "do", "does", "explain", "find", "for", "from", "give", "how", "i", "in", "is", "it", "its",
    "latest", "me", "metrics", "model", "my", "of", "on", "open", "or", "our", "please", "project", "projects",
    "show", "tell", "the", "their", "this", "to", "was", "what", "which", "with", "would", "you", "your",
}
_GENERAL_ML_TERMS = {
    "accuracy", "augmentation", "batch", "batch size", "cnn", "confusion matrix", "convnext", "convolution", "data leakage", "dataset split",
    "efficientnet", "epoch", "f1", "f1 score", "inference", "learning rate", "loss", "macro f1", "mobilenet",
    "optimizer", "overfitting", "precision", "recall", "resnet", "single label", "transfer learning", "underfitting", "vit",
}
_ACCOUNT_PATTERNS = (
    r"\bhow many (?:projects|models|runs)\b", r"\b(?:list|show|name) (?:all )?my projects\b",
    r"\bwhich of my projects\b", r"\bmy (?:recent|failed|completed|active|processing|queued) projects\b",
    r"\b(?:latest|newest|most recent) projects?\b", r"\bwhat(?: s| is) happening in my (?:workspace|account)\b",
    r"\b(?:anything|any project|any projects) (?:running|processing|training|failed|completed|queued)\b",
    r"\bprojects? (?:do i have|are training|are failed|are completed)\b",
    r"\b(?:do i|did i) have (?:any )?(?:failed|completed|active|processing|queued )?projects\b",
    r"\bwhich project is (?:currently )?(?:training|processing|failed|completed|queued)\b",
    r"\b(?:all|my) projects\b",
)
_PROJECT_DATA_TERMS = {
    "accepted", "accuracy", "architecture", "artifact", "artifacts", "cancel", "class", "classes", "collection",
    "compare", "comparison", "confusion", "dataset", "download", "evaluation", "export", "fail", "failed", "f1",
    "history", "images", "latency", "loss", "macro", "metrics", "model", "models", "performance", "precision",
    "progress", "project", "recall", "recommend", "recommendation", "report", "retry", "run", "runs", "split", "status",
    "train", "trained", "training", "why", "best", "faster", "previous", "latest", "result", "results", "retention", "next", "ready",
}
_FOLLOW_UP = re.compile(r"\b(?:it|that|this|its|they|them|why|which one|the other|the previous|the faster|the best|same one|what about|how do i download it)\b", re.I)
_GENERAL_DEFINITIONS = {
    "macro f1": "Macro F1 is the arithmetic mean of the F1 score for each class. Each class counts equally, regardless of its test-set size.",
    "weighted f1": "Weighted F1 averages the class F1 scores using each class’s number of test examples as its weight.",
    "confusion matrix": "A confusion matrix counts test examples by their true class and the class predicted by the model. Its diagonal contains correct predictions; off-diagonal entries show which classes were confused.",
    "data leakage": "Data leakage happens when information from the test set or future data influences training or model selection. It can make reported test performance too optimistic.",
    "transfer learning": "Transfer learning starts from a model whose weights were learned on another dataset, then adapts those weights to the current image classes.",
    "overfitting": "Overfitting is when a model fits its training examples closely but performs worse on new examples. A gap between training and validation performance can be one sign.",
    "underfitting": "Underfitting is when a model has not learned enough of the task to perform well even on its training data.",
    "learning rate": "The learning rate controls how large the model’s weight updates are during training.",
    "batch size": "Batch size is the number of training examples processed together for one model update.",
    "precision": "Precision is the share of a class’s predicted positives that are correct.",
    "recall": "Recall is the share of a class’s true examples that the model correctly identifies.",
    "accuracy": "Accuracy is the share of test predictions that match the true class.",
    "f1": "F1 is the harmonic mean of precision and recall, combining both into one measure.",
    "epoch": "An epoch is one complete pass through the training examples.",
    "inference latency": "Inference latency is the measured time a model takes to make a prediction under the recorded benchmark conditions.",
}


def _words(value: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", value.casefold())


def _normalized(value: str) -> str:
    return " ".join(_words(value))


def project_match_score(question: str, name: str) -> float:
    """Score a name against natural phrasing, including a partial or typoed name."""
    normalized_question = _normalized(question)
    normalized_name = _normalized(name)
    if not normalized_question or not normalized_name:
        return 0.0
    if normalized_name in normalized_question:
        return 1.0

    query_words = [word for word in _words(question) if word not in _STOP_WORDS]
    name_words = _words(name)
    if not query_words or not name_words:
        return 0.0

    token_scores = [max(SequenceMatcher(None, token, query).ratio() for query in query_words) for token in name_words]
    coverage = sum(score >= 0.78 for score in token_scores) / len(name_words)
    single_token_score = max((score for score in token_scores if score >= 0.78), default=0.0)
    ngrams = [" ".join(query_words[index:index + width])
              for width in range(1, min(len(query_words), len(name_words) + 2) + 1)
              for index in range(0, max(1, len(query_words) - width + 1))]
    phrase_score = max((SequenceMatcher(None, normalized_name, phrase).ratio() for phrase in ngrams), default=0.0)
    return max(coverage * 0.9, single_token_score * 0.78, phrase_score)


def _rank_projects(question: str, projects: list[dict[str, Any]]) -> list[tuple[float, dict[str, Any]]]:
    ranked = sorted(((project_match_score(question, str(item["name"])), item) for item in projects),
                    key=lambda pair: (-pair[0], str(pair[1]["name"]).casefold()))
    return [item for item in ranked if item[0] >= 0.61]


def _is_general_ml(question: str) -> bool:
    normalized = _normalized(question)
    if not re.search(r"\b(?:what is|what does|define|explain|difference between|how does|how do)\b", normalized):
        return False
    words = set(normalized.split())
    if words & {"my", "project", "dataset", "model's", "this", "that", "these"}:
        return False
    return any(term in normalized for term in _GENERAL_ML_TERMS)


def local_definition_answer(question: str) -> str | None:
    """Answer common platform glossary questions from reviewed local wording."""
    normalized = _normalized(question)
    if not _is_general_ml(question) or not re.search(r"\b(?:what is|what are|define|explain|meaning of)\b", normalized):
        return None
    for term in sorted(_GENERAL_DEFINITIONS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(term)}\b", normalized):
            return _GENERAL_DEFINITIONS[term]
    return None


def needs_project_data(question: str, history: list[dict[str, str]]) -> bool:
    if _is_general_ml(question):
        return False
    normalized = _normalized(question)
    if any(re.search(pattern, normalized) for pattern in _ACCOUNT_PATTERNS):
        return True
    words = set(normalized.split())
    if words & _PROJECT_DATA_TERMS:
        return True
    return bool(history and _FOLLOW_UP.search(question))


def _account_question(question: str) -> bool:
    normalized = _normalized(question)
    return any(re.search(pattern, normalized) for pattern in _ACCOUNT_PATTERNS) or bool(
        re.search(r"\b(?:across|among|between) (?:all )?my projects\b", normalized)
    )


def _has_named_project_reference(question: str) -> bool:
    normalized = _normalized(question)
    before_project = re.search(r"\b([a-z0-9]+(?:\s+[a-z0-9]+){0,4})\s+project\b", normalized)
    if before_project:
        phrase = [word for word in before_project.group(1).split() if word not in _STOP_WORDS]
        if phrase:
            return True
    after_project = re.search(r"\bproject\s+(?:called|named)\s+([a-z0-9]+(?:\s+[a-z0-9]+){0,4})", normalized)
    return bool(after_project and after_project.group(1).strip())


def _session_project(history: list[dict[str, str]], projects: list[dict[str, Any]]) -> dict[str, Any] | None:
    # Resolve only a recent validated owner project name present in this session's
    # bounded conversation. Returned UUIDs are still checked by project_data_for_user.
    for message in reversed(history[-6:]):
        ranked = _rank_projects(str(message.get("content") or ""), projects)
        if ranked and (len(ranked) == 1 or ranked[0][0] - ranked[1][0] >= 0.12):
            return ranked[0][1]
    return None


def list_owned_projects(settings: Settings, user_id: UUID) -> list[dict[str, Any]]:
    with user_connection(settings, user_id) as connection:
        rows = connection.execute(text("""
            SELECT p.id, p.name, p.status, p.created_at, p.updated_at,
                   p.selected_architectures AS architectures,
                   (SELECT count(*) FROM public.project_classes c WHERE c.project_id = p.id) AS class_count
            FROM public.projects p
            WHERE p.owner_id = :owner AND p.deleted_at IS NULL
            ORDER BY p.updated_at DESC, p.id ASC LIMIT 250
        """), {"owner": user_id}).mappings().all()
    return [dict(row) for row in rows]


def _account_context(settings: Settings, user_id: UUID, question: str) -> dict[str, Any]:
    with user_connection(settings, user_id) as connection:
        counts = connection.execute(text("""
            SELECT count(*) AS total,
                   count(*) FILTER (WHERE status = 'draft') AS drafts,
                   count(*) FILTER (WHERE status IN ('queued','processing')) AS active,
                   count(*) FILTER (WHERE status = 'completed') AS completed,
                   count(*) FILTER (WHERE status = 'partially_completed') AS partial,
                   count(*) FILTER (WHERE status = 'failed') AS failed,
                   count(*) FILTER (WHERE status = 'cancelled') AS cancelled
            FROM public.projects WHERE owner_id = :owner AND deleted_at IS NULL
        """), {"owner": user_id}).mappings().one()

        result: dict[str, Any] = {key: int(value or 0) for key, value in dict(counts).items()}
        wants_names = bool(re.search(r"\b(?:which|list|show|name|recent|latest|newest|failed|completed|active|training|running|processing|queued)\b", question, re.I))
        if wants_names:
            rows = connection.execute(text("""
                SELECT p.name, p.status, p.updated_at,
                       (SELECT count(*) FROM public.project_classes c WHERE c.project_id = p.id) AS class_count
                FROM public.projects p WHERE p.owner_id = :owner AND p.deleted_at IS NULL
                ORDER BY p.updated_at DESC, p.id ASC LIMIT 10
            """), {"owner": user_id}).mappings().all()
            result["projects"] = [dict(row) for row in rows]

        if re.search(r"\b(?:highest|best|top)\b.*\b(?:accuracy|f1|model|score)\b|\bwhich project.*\b(?:accuracy|f1|model)\b", question, re.I):
            best = connection.execute(text("""
                SELECT p.name, b.architecture, b.accuracy, b.macro_f1, b.score, r.created_at
                FROM public.projects p
                JOIN public.evaluation_runs r ON r.project_id = p.id
                JOIN public.evaluation_benchmarks b ON b.run_id = r.id
                WHERE p.owner_id = :owner AND p.deleted_at IS NULL
                  AND r.status IN ('completed','partially_completed')
                  AND (r.retention_expires_at IS NULL OR r.retention_expires_at > now())
                ORDER BY CASE WHEN :metric = 'f1' THEN b.macro_f1 ELSE b.accuracy END DESC NULLS LAST,
                         r.created_at DESC, b.architecture LIMIT 1
            """), {"owner": user_id, "metric": "f1" if re.search(r"\bf1\b", question, re.I) else "accuracy"}).mappings().one_or_none()
            result["highest_recorded_model"] = dict(best) if best else None
            result["comparison_note"] = "Metrics from different projects may use different datasets, classes, splits, or hardware and are not a controlled comparison."
    return result


def _failure_summary(code: str | None) -> str | None:
    return {
        "insufficient_images": "The project could not collect enough suitable images for every class.",
        "dataset_preparation_failed": "Dataset preparation could not finish. A more specific cause was not recorded.",
        "stale_worker": "The processing worker stopped responding before the job finished.",
        "dispatch_unavailable": "The processing service could not start the queued job.",
        "invalid_snapshot": "The saved project setup was unavailable to processing.",
        "cancelled": "Processing was cancelled.",
    }.get(code or "", "Processing could not finish. The saved status does not include a more specific client-safe reason.") if code else None


def _safe_training_config(value: object) -> dict[str, int | float | bool | str]:
    """Keep ordinary hyperparameters, never arbitrary JSON config."""
    allowed = {"epochs", "batch_size", "learning_rate", "optimizer", "weight_decay", "scheduler",
               "early_stopping", "patience", "input_size", "seed", "fine_tune"}
    if not isinstance(value, dict):
        return {}
    safe: dict[str, int | float | bool | str] = {}
    for key in allowed:
        item = value.get(key)
        if isinstance(item, bool):
            safe[key] = item
        elif isinstance(item, int) and abs(item) <= 1_000_000_000:
            safe[key] = item
        elif isinstance(item, float) and abs(item) <= 1_000_000_000:
            safe[key] = item
        elif isinstance(item, str) and re.fullmatch(r"[A-Za-z0-9 _.-]{1,40}", item):
            safe[key] = item
    return safe


def project_data_for_user(settings: Settings, user_id: UUID, project_id: UUID, question: str) -> dict[str, Any]:
    """Return small, selected project facts after owner and deletion checks."""
    wants_runs = bool(re.search(r"\b(?:previous|older|earlier|history|runs?)\b", question, re.I))
    wants_training = bool(re.search(r"\b(?:training|train|epoch|loss|curve|overfit)\b", question, re.I))
    wants_confusion = bool(re.search(r"\bconfusion\b", question, re.I))
    wants_class_metrics = bool(re.search(r"\b(?:class|per-class|each class|precision|recall|f1|metrics)\b", question, re.I))
    run_limit = 3 if wants_runs else 1
    with user_connection(settings, user_id) as connection:
        project = connection.execute(text("""
            SELECT p.id, p.name, p.status, p.created_at, p.updated_at,
                   p.selected_architectures AS architectures,
                   (SELECT count(*) FROM public.project_classes c WHERE c.project_id = p.id) AS class_count,
                   j.id AS job_id, j.status AS job_status, j.stage AS job_stage,
                   j.error_code
            FROM public.projects p
            LEFT JOIN LATERAL (
              SELECT id, status, stage, error_code
              FROM public.processing_jobs WHERE project_id = p.id ORDER BY created_at DESC, id DESC LIMIT 1
            ) j ON true
            WHERE p.id = :project AND p.owner_id = :owner AND p.deleted_at IS NULL
        """), {"project": project_id, "owner": user_id}).mappings().one_or_none()
        if project is None:
            raise LookupError("project_unavailable")

        classes = connection.execute(text("""
            SELECT name, description FROM public.project_classes
            WHERE project_id = :project ORDER BY position, id LIMIT 5
        """), {"project": project_id}).mappings().all()
        analysis = connection.execute(text("""
            SELECT result FROM public.project_analyses a JOIN public.projects p ON p.id = a.project_id
            WHERE a.project_id = :project AND a.input_version = p.input_version
              AND a.confirmed_at IS NOT NULL AND p.owner_id = :owner AND p.deleted_at IS NULL
            ORDER BY a.created_at DESC LIMIT 1
        """), {"project": project_id, "owner": user_id}).scalar_one_or_none()

        runs = connection.execute(text("""
            SELECT r.id, r.status, r.test_size, r.created_at, r.retention_expires_at, r.dataset_stats,
                   best_epoch, training_history
            FROM public.evaluation_runs r JOIN public.projects p ON p.id = r.project_id
            WHERE r.project_id = :project AND p.owner_id = :owner AND p.deleted_at IS NULL
              AND (r.retention_expires_at IS NULL OR r.retention_expires_at > now())
            ORDER BY r.created_at DESC, r.id DESC LIMIT :limit
        """), {"project": project_id, "owner": user_id, "limit": run_limit}).mappings().all()

        run_data: list[dict[str, Any]] = []
        for index, run in enumerate(runs):
            run_id = run["id"]
            benchmarks = connection.execute(text("""
                SELECT architecture, accuracy, macro_precision, macro_recall, macro_f1,
                       weighted_precision, weighted_recall, weighted_f1, latency_ms_median,
                       end_to_end_latency_ms, duration_seconds, total_params, trainable_params,
                       artifact_size_bytes, score, artifact_available, class_map, config
                FROM public.evaluation_benchmarks WHERE run_id = :run ORDER BY architecture LIMIT 5
            """), {"run": run_id}).mappings().all()
            model_rows: list[dict[str, Any]] = []
            for benchmark in benchmarks:
                row = dict(benchmark)
                architecture = str(row["architecture"])
                row["training_config"] = _safe_training_config(row.pop("config", None))
                row.pop("versions", None)
                if wants_class_metrics:
                    metric_rows = connection.execute(text("""
                        SELECT class_label, support, accuracy, precision, recall, f1
                        FROM public.evaluation_class_metrics
                        WHERE run_id = :run AND architecture = :architecture ORDER BY class_label LIMIT 5
                    """), {"run": run_id, "architecture": architecture}).mappings().all()
                    row["class_metrics"] = [dict(item) for item in metric_rows]
                if wants_confusion:
                    confusion = connection.execute(text("""
                        SELECT matrix, normalized_matrix, labels FROM public.evaluation_confusion
                        WHERE run_id = :run AND architecture = :architecture
                    """), {"run": run_id, "architecture": architecture}).mappings().one_or_none()
                    row["confusion"] = dict(confusion) if confusion else None
                artifacts = connection.execute(text("""
                    SELECT format, status, size_bytes, expires_at FROM public.model_artifacts
                    WHERE project_id = :project AND run_id = :run AND architecture = :architecture
                    ORDER BY format LIMIT 8
                """), {"project": project_id, "run": run_id, "architecture": architecture}).mappings().all()
                row["artifacts"] = [dict(item) for item in artifacts]
                model_rows.append(row)
            recommendations = connection.execute(text("""
                SELECT kind, architecture, reason, score FROM public.evaluation_recommendations
                WHERE run_id = :run ORDER BY score DESC NULLS LAST, architecture LIMIT 5
            """), {"run": run_id}).mappings().all()
            run_item: dict[str, Any] = {
                "run_label": "latest" if index == 0 else f"previous run {index}",
                "status": run["status"], "created_at": run["created_at"], "test_size": run["test_size"],
                "retention_expires_at": run["retention_expires_at"],
                "dataset": run["dataset_stats"] or {}, "best_epoch": run["best_epoch"],
                "models": model_rows, "recommendations": [dict(item) for item in recommendations],
            }
            if wants_training:
                history = run["training_history"] or []
                if isinstance(history, dict):
                    values = [{"architecture": architecture, **point}
                              for architecture, points in history.items() if isinstance(points, list)
                              for point in points[-20:] if isinstance(point, dict)]
                elif isinstance(history, list):
                    values = [item for item in history[-100:] if isinstance(item, dict)]
                else:
                    values = []
                allowed = {"architecture", "epoch", "train_loss", "train_accuracy", "validation_loss", "validation_accuracy"}
                run_item["training_history"] = [{key: point[key] for key in allowed if key in point} for point in values]
            run_data.append(run_item)

    project_data = dict(project)
    project_data.pop("id", None)
    project_data.pop("job_id", None)
    project_data["current_job"] = {
        "status": project_data.pop("job_status", None),
        "stage": project_data.pop("job_stage", None),
        "failure_summary": _failure_summary(project_data.pop("error_code", None)),
    }
    project_data["classes"] = [dict(item) for item in classes]
    if isinstance(analysis, dict) and isinstance(analysis.get("classes"), list):
        project_data["confirmed_class_analysis"] = [
            {key: item[key] for key in ("normalized_label", "complexity", "target_images_min", "target_images_max") if key in item}
            for item in analysis["classes"] if isinstance(item, dict)
        ][:5]
    else:
        project_data["confirmed_class_analysis"] = None
    project_data["evaluation_runs"] = run_data
    return project_data


def build_context(settings: Settings, user_id: UUID, question: str, history: list[dict[str, str]],
                  page_project_id: UUID | None) -> dict[str, Any]:
    """Resolve request scope locally; send only the necessary owner-scoped data to Gemini."""
    projects = list_owned_projects(settings, user_id)
    account_question = _account_question(question)
    ranked = _rank_projects(question, projects)
    explicit = bool(ranked)

    selected: dict[str, Any] | None = None
    clarification: str | None = None
    if explicit:
        if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 0.12:
            names = ", ".join(str(item[1]["name"]) for item in ranked[:5])
            clarification = f"I found more than one project that may match: {names}. Which one do you mean?"
        else:
            selected = ranked[0][1]
    elif not account_question and _has_named_project_reference(question):
        clarification = "I couldn’t match that project name to a project in your account. Please check the name and try again."

    if not explicit and not account_question and needs_project_data(question, history):
        if clarification is None:
            context_project = _session_project(history, projects) if _FOLLOW_UP.search(question) else None
            if context_project is not None:
                selected = context_project
            elif page_project_id is not None:
                selected = next((item for item in projects if item["id"] == page_project_id), None)
            elif len(projects) == 1:
                selected = projects[0]
            elif len(projects) > 1:
                names = ", ".join(str(item["name"]) for item in projects[:5])
                suffix = "" if len(projects) <= 5 else ", and others"
                clarification = f"Which project should I use? Your projects include {names}{suffix}."

    account = _account_context(settings, user_id, question) if account_question else None
    project = None
    project_needed = selected is not None and (explicit or needs_project_data(question, history))
    navigation_destination = None
    if project_needed and selected is not None:
        project = project_data_for_user(settings, user_id, UUID(str(selected["id"])), question)
        project_id = str(selected["id"])
        project_status = str(selected.get("status") or "")
        if project_status == "draft":
            navigation_destination = f"/dashboard/projects/new?draft={project_id}"
        elif project_status in {"queued", "processing", "failed", "cancelled"}:
            navigation_destination = f"/dashboard/projects/{project_id}/processing"
        else:
            navigation_destination = f"/dashboard/projects/{project_id}/results"

    docs: list[dict[str, str]] = []
    local_words = set(_words(question))
    scored = []
    for title, body in PLATFORM_KNOWLEDGE:
        body_words = set(_words(title + " " + body))
        overlap = len(local_words & body_words) / max(1, len(local_words))
        scored.append((overlap, title, body))
    for _, title, body in sorted(scored, key=lambda row: (-row[0], row[1]))[:4]:
        docs.append({"title": title, "body": body})

    # Published owner-neutral platform documents add to, but never override, the
    # code-verified knowledge. Private user data is retrieved in separate queries.
    with user_connection(settings, user_id) as connection:
        published = connection.execute(text("""
            SELECT id, title, body FROM public.knowledge_documents
            WHERE published = true AND search_vector @@ plainto_tsquery('english', :query)
            ORDER BY ts_rank(search_vector, plainto_tsquery('english', :query)) DESC, id LIMIT 3
        """), {"query": question[:300]}).mappings().all()
    for row in published:
        docs.append({"id": str(row["id"]), "title": str(row["title"])[:120], "body": str(row["body"])[:1200]})

    if account_question:
        intent = "account"
    elif project is not None:
        intent = "project"
    elif _is_general_ml(question):
        intent = "machine_learning"
    else:
        intent = "general"
    return {"intent": intent, "platform_documents": docs, "account": account,
            "project": project, "clarification": clarification,
            "local_answer": local_definition_answer(question) if project is None and not account_question else None,
            "navigation_destination": navigation_destination}

