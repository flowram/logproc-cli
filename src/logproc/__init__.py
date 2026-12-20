"""logproc - пакет для разбора и анализа логов веб-сервера."""
__version__ = "1.0.0"

from .analyzers import LogAnalyzer, LogFormatError
from .logger import setup_logging
from .pipeline import LogPipeline

__all__ = ["LogAnalyzer", "LogFormatError", "LogPipeline", "setup_logging",
           "__version__"]
