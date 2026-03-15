import os
import logging

from backend.utils.embedder import OllamaEmbedder
from backend.memory.vector_store import vector_store

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {'.txt', '.md', '.json', '.pdf', '.docx'}

embedder = OllamaEmbedder()


SKIP_FILENAMES = {"package-lock.json", "package.json", "server_logs.txt", "requirements.txt"}


def _read_text_file(file_path):
    """Read a text file, trying UTF-8 first then UTF-16."""
    for enc in ("utf-8", "utf-16", "latin-1"):
        try:
            with open(file_path, "r", encoding=enc) as f:
                text = f.read()
            if "\x00" not in text:
                return text
        except (UnicodeDecodeError, UnicodeError):
            continue
    return ""


def extract_text(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    basename = os.path.basename(file_path)

    if basename in SKIP_FILENAMES:
        return ""

    try:
        if ext in ['.txt', '.md', '.json']:
            return _read_text_file(file_path)

        elif ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(file_path)
            text = ""
            for page in reader.pages[:10]:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
            return text

        elif ext == ".docx":
            import docx
            doc = docx.Document(file_path)
            return "\n".join([p.text for p in doc.paragraphs[:200]])

    except Exception as e:
        logger.warning(f"Could not extract text from {file_path}: {e}")

    return ""


def get_target_directories():
    """Returns a list of common Windows user directories."""
    user_profile = os.environ.get('USERPROFILE')
    onedrive = os.environ.get('OneDrive')

    dirs = []
    if user_profile:
        dirs.extend([
            os.path.join(user_profile, "Documents"),
            os.path.join(user_profile, "Desktop"),
            os.path.join(user_profile, "Downloads"),
        ])
    if onedrive:
        dirs.append(onedrive)

    return [d for d in dirs if os.path.exists(d)]


def index_all_folders():
    """Automatically finds specific user directories and indexes them."""
    target_dirs = get_target_directories()
    total_indexed = 0

    for directory in target_dirs:
        total_indexed += index_directory(directory)

    return total_indexed


def index_directory(directory):
    """Scans a directory and indexes supported files into ChromaDB using explicit embeddings."""
    if not os.path.exists(directory):
        return 0

    documents = []
    metadatas = []
    ids = []
    total_indexed = 0

    logger.info(f"Scanning directory {directory} for indexing...")
    try:
        for root, dirs, files in os.walk(directory):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in [
                'node_modules', 'venv', '__pycache__', 'AppData', 'Local Settings',
            ]]

            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in SUPPORTED_EXTENSIONS:
                    filepath = os.path.join(root, file)

                    text = extract_text(filepath)
                    if not text or len(text.strip()) < 20:
                        continue

                    text = text[:8000]

                    documents.append(text)
                    metadatas.append({"filename": file, "path": filepath})
                    ids.append(filepath)

            if len(documents) >= 50:
                embeddings = embedder.encode(documents)
                vector_store.add_documents(ids, documents, embeddings=embeddings, metadatas=metadatas)
                logger.info(f"Indexed batch of {len(documents)} files from {directory}...")
                total_indexed += len(documents)
                documents = []
                metadatas = []
                ids = []

    except Exception as e:
        logger.error(f"Error walking {directory}: {e}")

    if documents:
        embeddings = embedder.encode(documents)
        vector_store.add_documents(ids, documents, embeddings=embeddings, metadatas=metadatas)
        logger.info(f"Indexed final batch of {len(documents)} files from {directory}.")
        total_indexed += len(documents)

    return total_indexed
