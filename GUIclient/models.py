from dataclasses import dataclass
from typing import Optional

@dataclass
class Message:
    user_name: str
    text: str
    message_type: str  # "chat_message", "login_message"
    file_path: Optional[str] = None

@dataclass
class UserProfile:
    user_name: str
    avatar_url: Optional[str] = None