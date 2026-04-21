from dataclasses import dataclass
from enum import IntEnum

class JobStatus(IntEnum):
    PENDING = 0
    PROCESSING = 1
    COMPLETED = 2
    FAILED = 3

@dataclass
class IngestJob:
    upload_id: str
    total_files: int
    status: JobStatus = JobStatus.PENDING
    processed_files: int = 0
    failed_files: int = 0
