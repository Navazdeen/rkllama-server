from dataclasses import asdict, dataclass
import threading
from typing import Callable, Dict, List, Optional, TypedDict, TYPE_CHECKING

from rkllm_server.core.rkllm import RKLLM
from rkllm_server.db.chat_database import ChatDatabase, sessionManager

if TYPE_CHECKING:
    from rkllm_server.inference import (
        ModelAPI,
        ModelManager,
        ModelResourceManager,
    )


@dataclass
class DownloadProgress:
    """Download progress tracking"""

    downloaded: int = 0
    total: int = 0
    filename: str = ""
    percent: float = 0.0

    def format_size(self, size_bytes: int | float) -> str:
        """Format bytes to human-readable format"""
        for unit in ["B", "KB", "MB", "GB"]:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f}{unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f}TB"

    def get_progress_bar(self, length: int = 30) -> str:
        """Generate text progress bar"""
        if self.total == 0:
            return "⏳ Waiting..."

        filled = int(length * self.downloaded / self.total)
        bar = "█" * filled + "░" * (length - filled)
        return f"[{bar}] {self.percent:.1f}%"

    def get_status_text(self) -> str:
        """Get formatted status text"""
        downloaded_fmt = self.format_size(self.downloaded)
        total_fmt = self.format_size(self.total)

        if self.total == 0:
            return f"⏳ Scanning: {self.filename}"

        return f"{self.get_progress_bar()}\n{downloaded_fmt} / {total_fmt} ({self.percent:.1f}%)"


class ProgressTracker:
    """Track download progress with callbacks"""

    def __init__(
        self, progress_callback: Optional[Callable[[DownloadProgress], None]] = None
    ):
        """
        Initialize progress tracker

        Args:
            progress_callback: Callback function called with DownloadProgress object
        """
        self.progress = DownloadProgress()
        self.progress_callback = progress_callback
        self.lock = threading.Lock()

    def update(self, downloaded: int, total: int, filename: str = ""):
        """Update progress"""
        with self.lock:
            self.progress.downloaded = downloaded
            self.progress.total = total
            self.progress.filename = filename

            if total > 0:
                self.progress.percent = (downloaded / total) * 100
            else:
                self.progress.percent = 0.0

            if self.progress_callback:
                self.progress_callback(self.progress)

    def get_current_progress(self) -> DownloadProgress:
        """Get current progress"""
        with self.lock:
            return DownloadProgress(
                downloaded=self.progress.downloaded,
                total=self.progress.total,
                filename=self.progress.filename,
                percent=self.progress.percent,
            )


@dataclass
class ModelMetadata:
    """Model metadata from modelfile"""

    name: str
    platform: str = "rk3588"
    system_prompt: str = "You are a helpful assistant."
    max_context_length: int = 4096
    max_new_tokens: int = 4096
    temperature: float = 0.8
    top_k: int = 1
    top_p: float = 0.9
    description: str = ""
    model_type: str = "rkllm"
    created_at: str = ""

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> "ModelMetadata":
        """Create from dictionary"""
        return cls(**data)


class ThinkingUpdates(TypedDict):
    """Type definition for thinking updates storage"""

    current: List[str]
    lock: threading.Lock


class Config:
    """
    Container for global variables used across the Gradio app.
    """

    # Global variables
    rkllm_model: RKLLM | None = None
    model_name: str = ""
    target_platform: str = "rk3588"
    lock = threading.Lock()
    model_manager: Optional["ModelManager"] = None
    resource_manager: Optional["ModelResourceManager"] = None
    model_api: Optional["ModelAPI"] = None
    session_manager: Optional["sessionManager"] = None

    # Session management with database
    sessions: Dict[str, List[Dict]] = {}
    current_session_id: str | None = None
    current_chat_id = None
    current_chat_title: str | None = None
    chat_db: Optional[ChatDatabase] = None
    title_updated_for_chat = {}
    # Configuration parameters for web search and thinking
    search_config = {
        "n_iterations": 3,  # Default iterations
        "max_results": 3,  # Default max results per search
        "info_length_threshold": 500,  # Default info threshold
    }

    # Thinking phase updates storage (for live updates)
    thinking_updates: ThinkingUpdates = {
        "current": [],
        "lock": threading.Lock(),
    }
    # Configuration
    MAX_HISTORY_MESSAGES = 20  # Keep last N messages before summarizing
    MAX_CONTEXT_LENGTH = 4000  # Max tokens for context to model
