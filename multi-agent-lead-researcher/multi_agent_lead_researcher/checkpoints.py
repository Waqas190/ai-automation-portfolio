"""Long-horizon checkpoint persistence (filesystem JSON)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from multi_agent_lead_researcher.models import CheckpointRecord, PipelineState, StageName


class CheckpointStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, state: PipelineState, stage_completed: StageName) -> CheckpointRecord:
        now = datetime.now(timezone.utc).isoformat()
        checkpoint_id = f"cp_{uuid4().hex[:10]}"
        record = CheckpointRecord(
            checkpoint_id=checkpoint_id,
            run_id=state.run_id,
            stage_completed=stage_completed,
            created_at=now,
            state=state.model_copy(deep=True),
        )
        path = self.root / f"{state.run_id}_{stage_completed.value}_{checkpoint_id}.json"
        path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
        if checkpoint_id not in state.checkpoints:
            state.checkpoints.append(checkpoint_id)
        # Index latest per run
        index_path = self.root / f"{state.run_id}_index.json"
        index = []
        if index_path.is_file():
            index = json.loads(index_path.read_text(encoding="utf-8"))
        index.append(
            {
                "checkpoint_id": checkpoint_id,
                "stage_completed": stage_completed.value,
                "created_at": now,
                "path": path.name,
            }
        )
        index_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
        return record

    def load(self, checkpoint_id: str) -> CheckpointRecord:
        matches = list(self.root.glob(f"*_{checkpoint_id}.json"))
        if not matches:
            raise FileNotFoundError(f"Checkpoint '{checkpoint_id}' not found.")
        data = json.loads(matches[0].read_text(encoding="utf-8"))
        return CheckpointRecord.model_validate(data)

    def list_for_run(self, run_id: str) -> list[dict]:
        index_path = self.root / f"{run_id}_index.json"
        if not index_path.is_file():
            return []
        return json.loads(index_path.read_text(encoding="utf-8"))
