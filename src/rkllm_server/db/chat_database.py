"""
Chat History Database Management

Handles persisting chat sessions and messages to SQLite database.
Features:
- Auto-generate chat titles from first user message
- Save/load chat history
- Search chats by title or model
- Clean up old chats
"""

import os
import sqlite3
import threading
from datetime import datetime
import time
from typing import Dict, List, Optional, TYPE_CHECKING, Tuple
import uuid
import rkllm_server.core.rkllm as rkllm_module

if TYPE_CHECKING:
    from rkllm_server.utils.utils import Config

# Get the directory where this file is located (rkllm_server folder)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(CURRENT_DIR, "chat_history.db")
DB_DIR = os.path.dirname(DB_PATH)

# Ensure database directory exists
os.makedirs(DB_DIR, exist_ok=True)
print(f"[ChatDB] Database path: {DB_PATH}")

# Thread-safe database operations
db_lock = threading.Lock()


class ChatDatabase:
    """SQLite database for chat history management."""

    def __init__(self, db_path: str = DB_PATH):
        """Initialize database connection."""
        self.db_path = db_path
        self.initDatabase()

    def getConnection(self):
        """Get database connection."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def initDatabase(self):
        """Create database schema if not exists."""
        with db_lock:
            conn = self.getConnection()
            cursor = conn.cursor()

            # Create chats table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS chats (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    model TEXT NOT NULL,
                    platform TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    message_count INTEGER DEFAULT 0
                )
            """
            )

            # Create messages table
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
                )
            """
            )

            conn.commit()
            conn.close()

    def createChat(self, chat_id: str, model: str, platform: str = "rk3588") -> bool:
        """Create new chat session in database."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                # Generate initial title from model name
                title = self._generateTitleFromModel(model)
                now = datetime.now().isoformat()

                cursor.execute(
                    """
                    INSERT INTO chats (id, title, model, platform, created_at, updated_at, message_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                    (chat_id, title, model, platform, now, now, 0),
                )

                conn.commit()
                conn.close()
                return True
            except Exception as e:
                print(f"❌ Error creating chat: {str(e)}")
                return False

    def addMessage(self, chat_id: str, role: str, content: str) -> bool:
        """Add message to chat."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()
                now = datetime.now().isoformat()

                cursor.execute(
                    """
                    INSERT INTO messages (chat_id, role, content, timestamp)
                    VALUES (?, ?, ?, ?)
                """,
                    (chat_id, role, content, now),
                )

                # Update chat's updated_at and message_count
                cursor.execute(
                    """
                    UPDATE chats 
                    SET updated_at = ?, message_count = message_count + 1
                    WHERE id = ?
                """,
                    (now, chat_id),
                )

                conn.commit()
                conn.close()
                return True
            except Exception as e:
                print(f"❌ Error adding message: {str(e)}")
                return False

    def updateChatTitle(self, chat_id: str, new_title: str) -> bool:
        """Update chat title (called when first user message arrives)."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()
                now = datetime.now().isoformat()

                cursor.execute(
                    """
                    UPDATE chats 
                    SET title = ?, updated_at = ?
                    WHERE id = ?
                """,
                    (new_title, now, chat_id),
                )

                conn.commit()
                conn.close()
                return True
            except Exception as e:
                print(f"❌ Error updating title: {str(e)}")
                return False

    def getChat(self, chat_id: str) -> Optional[Dict]:
        """Get chat info by ID."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                cursor.execute("SELECT * FROM chats WHERE id = ?", (chat_id,))
                row = cursor.fetchone()
                conn.close()

                if row:
                    return dict(row)
                return None
            except Exception as e:
                print(f"❌ Error getting chat: {str(e)}")
                return None

    def getChatMessages(self, chat_id: str) -> List[Dict]:
        """Get all messages for a chat."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    SELECT role, content FROM messages 
                    WHERE chat_id = ? 
                    ORDER BY timestamp ASC
                """,
                    (chat_id,),
                )

                rows = cursor.fetchall()
                conn.close()

                return [dict(row) for row in rows]
            except Exception as e:
                print(f"❌ Error getting messages: {str(e)}")
                return []

    def getAllChats(self) -> List[Dict]:
        """Get all chats, ordered by updated_at descending."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    SELECT * FROM chats 
                    ORDER BY updated_at DESC
                """
                )

                rows = cursor.fetchall()
                conn.close()

                return [dict(row) for row in rows]
            except Exception as e:
                print(f"❌ Error getting all chats: {str(e)}")
                return []

    def searchChats(self, query: str) -> List[Dict]:
        """Search chats by title or model."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                search_term = f"%{query}%"
                cursor.execute(
                    """
                    SELECT * FROM chats 
                    WHERE title LIKE ? OR model LIKE ?
                    ORDER BY updated_at DESC
                """,
                    (search_term, search_term),
                )

                rows = cursor.fetchall()
                conn.close()

                return [dict(row) for row in rows]
            except Exception as e:
                print(f"❌ Error searching chats: {str(e)}")
                return []

    def deleteChat(self, chat_id: str) -> bool:
        """Delete chat and all its messages."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                # Messages will be deleted due to CASCADE
                cursor.execute("DELETE FROM chats WHERE id = ?", (chat_id,))

                conn.commit()
                conn.close()
                return True
            except Exception as e:
                print(f"❌ Error deleting chat: {str(e)}")
                return False

    def deleteAllChats(self) -> bool:
        """Delete all chats."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                cursor.execute("DELETE FROM messages")
                cursor.execute("DELETE FROM chats")

                conn.commit()
                conn.close()
                return True
            except Exception as e:
                print(f"❌ Error deleting all chats: {str(e)}")
                return False

    def chatExists(self, chat_id: str) -> bool:
        """Check if chat exists."""
        with db_lock:
            try:
                conn = self.getConnection()
                cursor = conn.cursor()

                cursor.execute("SELECT 1 FROM chats WHERE id = ?", (chat_id,))
                exists = cursor.fetchone() is not None

                conn.close()
                return exists
            except Exception as e:
                print(f"❌ Error checking chat: {str(e)}")
                return False

    @staticmethod
    def _generateTitleFromModel(model: str) -> str:
        """Generate chat title from model name."""
        # Remove file extensions and platform info
        title = model.split(".")[0]  # Remove .rkllm
        title = title.split("_rk")[0]  # Remove _rk3588 etc
        title = title.replace("-", " ").replace("_", " ")
        return f"Chat with {title.strip()}"

    @staticmethod
    def generateTitleFromMessage(message: str, model: str) -> str:
        """Generate appropriate title from first user message (simple extraction)."""
        try:
            # Take first 50 chars of message
            title = message.strip()[:50]

            # Remove special characters
            title = "".join(c for c in title if c.isalnum() or c in " -.,")

            # Capitalize
            title = title.strip()
            if len(title) > 1:
                title = title[0].upper() + title[1:]

            if title:
                return f"{title}"
            else:
                return ChatDatabase._generateTitleFromModel(model)
        except Exception:
            return ChatDatabase._generateTitleFromModel(model)

    @staticmethod
    def extractSummaryFromModelResponse(response: str, max_length: int = 60) -> str:
        """Extract and clean a model-generated summary for use as title."""
        try:
            if not response:
                return ""

            # Take first sentence or first max_length chars
            sentences = response.split(".")
            summary = sentences[0].strip() if sentences else response.strip()

            # Clean up
            summary = summary.replace("\n", " ").strip()
            summary = " ".join(summary.split())  # Normalize whitespace

            # Trim to max length
            if len(summary) > max_length:
                summary = summary[:max_length].rsplit(" ", 1)[0] + "..."

            # Capitalize first letter
            if summary and len(summary) > 0:
                summary = summary[0].upper() + summary[1:]

            return summary
        except Exception:
            return ""

    def getChatDisplayList(self) -> List[str]:
        """Get list of chat IDs with their titles for display."""
        chats = self.getAllChats()
        return [chat["id"] for chat in chats] if chats else []


    def getChatIdByTitleIndex(self, index: int) -> Optional[str]:
        """Get chat ID by its index in the list."""
        chat_list = self.getChatDisplayList()
        if 0 <= index < len(chat_list):
            return chat_list[index]
        return None


    def searchChatsByTitle(self, query: str) -> List[str]:
        """Search chats by title or model."""
        if not query:
            return self.getChatDisplayList()

        results = self.searchChats(query)
        return [chat["id"] for chat in results] if results else []


    def getChatTitlesDict(self) -> Dict[str, str]:
        """Get dictionary of chat IDs to their titles."""
        chats = self.getAllChats()
        return {chat["id"]: chat["title"] for chat in chats} if chats else {}


class sessionManager:
    """Database manager for chat history."""

    # Global database instance
    chatDb: Optional[ChatDatabase] = None

    def __init__(self, config: "Config") -> None:
        self.config = config
        sessionManager.initChatDatabase()

    def createNewSession(self) -> str:
        """Create a new chat session in database."""
        global current_session_id, current_chat_id, current_chat_title, chat_db, sessions

        if chat_db is None:
            sessionManager.chatDb = sessionManager.getChatDatabase()

        chat_id = str(uuid.uuid4())[:8]
        current_chat_id = chat_id
        current_session_id = chat_id

        chat_db.createChat(
            chat_id, self.config.model_name or "RKLLM", self.config.target_platform
        )
        self.config.sessions[chat_id] = []
        current_chat_title = chat_db._generateTitleFromModel(
            self.config.model_name or "RKLLM"
        )
        # Don't initialize in dict - let it be checked on first message
        return chat_id

    def getSessionList(self) -> List[str]:
        """Get list of all chat IDs from database."""
        global chat_db
        if chat_db is None:
            chat_db = sessionManager.getChatDatabase()

        chats = chat_db.getAllChats()
        return [chat["id"] for chat in chats] if chats else []

    def switchSession(self, session_id: str) -> Tuple[List[Dict], str | None]:
        """Switch to a different session from database."""
        global current_session_id, current_chat_id, current_chat_title, chat_db, sessions

        if chat_db is None:
            chat_db = sessionManager.getChatDatabase()

        if not chat_db.chatExists(session_id):
            return [], current_session_id

        current_session_id = session_id
        current_chat_id = session_id

        # Load from database
        messages = chat_db.getChatMessages(session_id)
        chat_info = chat_db.getChat(session_id)
        current_chat_title = chat_info["title"] if chat_info else session_id

        # Convert to Gradio format
        chat_history = []
        for msg in messages:
            chat_history.append({"role": msg["role"], "content": msg["content"]})

        self.config.sessions[session_id] = chat_history
        return chat_history, session_id

    def deleteSession(self, session_id: str) -> str:
        """Delete a session from database."""
        global current_session_id, current_chat_id, chat_db, sessions

        if chat_db is None:
            chat_db = sessionManager.getChatDatabase()

        # Delete from database
        if chat_db.deleteChat(session_id):
            # Remove from cache
            if session_id in self.config.sessions:
                del self.config.sessions[session_id]

            # If deleting current session, switch to another or create new
            if current_session_id == session_id:
                remaining_chats = self.getSessionList()
                if remaining_chats:
                    new_session_id = remaining_chats[0]
                    self.switchSession(new_session_id)
                else:
                    # No chats left, create new one
                    new_session_id = self.createNewSession()
                    current_session_id = new_session_id

            return f"✅ Chat deleted"
        return "❌ Cannot delete chat"

    def getCurrentHistory(self) -> List[Dict]:
        """Get current session history."""
        if current_session_id is None:
            return []
        return self.config.sessions.get(current_session_id, [])

    def buildContextFromHistory(
        self, history: List[Dict], max_messages: int = 10
    ) -> str:
        """Build context string from recent history for model input."""
        if not history:
            return ""

        # Use only last N messages to avoid too long context
        recent_messages = history[-max_messages:]
        context = "Recent conversation:\n"

        for msg in recent_messages:
            role = "User" if msg.get("role") == "user" else "Assistant"
            content = msg.get("content", "")
            # Truncate very long messages
            if len(content) > 200:
                content = content[:200] + "..."
            context += f"{role}: {content}\n"

        return context

    def summarizeHistory(self, history: List[Dict]) -> List[Dict]:
        """Summarize old messages when history gets too long."""
        if len(history) <= self.config.MAX_HISTORY_MESSAGES:
            return history

        # Keep only recent messages, summarize older ones
        messages_to_keep = history[-10:]  # Keep last 10 messages

        # Create a summary message of older conversations
        old_messages = history[:-10]
        summary_text = f"[📝 Conversation Summary: {len(old_messages)} previous messages discussing "

        # Extract key topics from old messages
        topics = set()
        for msg in old_messages:
            content = msg.get("content", "")[:50]  # First 50 chars
            if content:
                topics.add(content)

        summary_text += ", ".join(list(topics)[:3]) + "]"

        summary_msg = {
            "role": "system",
            "content": summary_text,
            "timestamp": datetime.now().isoformat(),
            "is_summary": True,
        }

        return [summary_msg] + messages_to_keep

    def generateTitleWithModel(self, user_message: str) -> str:
        """Use the model to generate a concise title/summary from user message."""

        if self.config.rkllm_model is None or not user_message:
            # Fallback to simple extraction if model not available
            return ChatDatabase.generateTitleFromMessage(
                user_message, self.config.model_name or "RKLLM"
            )

        try:
            with self.config.lock:
                # Create a prompt for title generation
                title_prompt = f"""Summarize the following user query in a short title (max 7 words). 
                Respond with ONLY the title, no explanation.

                User query: {user_message}

                Title:"""

                # Reset global state
                rkllm_module.global_text = []
                rkllm_module.global_state = -1

                # Run model inference
                model_thread = threading.Thread(
                    target=self.config.rkllm_model.run,
                    args=("user", False, title_prompt),
                )
                model_thread.start()

                # Collect output with timeout
                title_output = ""
                timeout = 10  # 10 second timeout
                start_time = time.time()

                while model_thread.is_alive() and (time.time() - start_time) < timeout:
                    while len(rkllm_module.global_text) > 0:
                        title_output += rkllm_module.global_text.pop(0)
                    time.sleep(0.01)

                model_thread.join(timeout=2)

                # Extract and clean the title
                if title_output.strip():
                    title = ChatDatabase.extractSummaryFromModelResponse(
                        title_output.strip()
                    )
                    if title:
                        print(f"✅ Model-generated title: '{title}'")
                        return title

        except Exception as e:
            print(f"⚠️ Error generating title with model: {str(e)}")

        # Fallback to simple extraction
        return ChatDatabase.generateTitleFromMessage(
            user_message, self.config.model_name or "RKLLM"
        )

    def addMessageToSession(self, role: str, content: str) -> None:
        """Add a message to current session history and save to database."""

        if sessionManager.chatDb is None:
            chat_db = sessionManager.getChatDatabase()
        else:
            chat_db = sessionManager.chatDb

        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        }

        self.config.sessions[current_session_id].append(message)

        # Save to database
        if current_chat_id:
            chat_db.addMessage(current_chat_id, role, content)

            # Update chat title from first user message using MODEL-BASED SUMMARIZATION
            if (
                role == "user"
                and current_chat_id not in self.config.title_updated_for_chat
            ):
                # Get fresh chat info from database
                chat_info = chat_db.getChat(current_chat_id)

                if chat_info:
                    # Use model to generate concise title from user message
                    new_title = self.generateTitleWithModel(content)

                    if new_title:
                        # Always update if it's not the auto-generated model title
                        current_auto_title = chat_db._generateTitleFromModel(
                            self.config.model_name or "RKLLM"
                        )
                        if new_title != current_auto_title:
                            # Update database with new title
                            chat_db.updateChatTitle(current_chat_id, new_title)
                            # Update global variable
                            self.config.current_chat_title = new_title
                            print(
                                f"✅ Chat title updated from '{current_auto_title}' to: '{new_title}'"
                            )

                        # Mark as updated
                        self.config.title_updated_for_chat[current_chat_id] = True

        # Summarize if too long
        if (
            len(self.config.sessions[current_session_id])
            > self.config.MAX_HISTORY_MESSAGES
        ):
            self.config.sessions[current_session_id] = self.summarizeHistory(
                self.config.sessions[current_session_id]
            )

    @staticmethod
    def initChatDatabase() -> ChatDatabase:
        """Initialize and return global database instance."""
        chatDb = sessionManager.chatDb
        if chatDb is None:
            chatDb = ChatDatabase()
            sessionManager.chatDb = chatDb
        return chatDb

    @staticmethod
    def getChatDatabase() -> ChatDatabase:
        """Get global database instance."""
        chatDb = sessionManager.chatDb
        if chatDb is None:
            chatDb = ChatDatabase()
            sessionManager.chatDb = chatDb
        return chatDb
