from threading import RLock

from app.schemas.conversation import ConversationSchema


class ConversationNotFoundError(LookupError):
    """Raised when a conversation does not exist."""


class InMemoryConversationRepository:
    """Thread-safe in-memory storage for active conversations."""

    def __init__(self) -> None:
        self._conversations: dict[str, ConversationSchema] = {}
        self._lock = RLock()

    def create(
        self,
        conversation: ConversationSchema,
    ) -> ConversationSchema:
        """Store a new conversation."""

        with self._lock:
            conversation_id = conversation.conversation_id

            if conversation_id in self._conversations:
                raise ValueError("Conversation already exists")

            stored = self._copy(conversation)
            self._conversations[conversation_id] = stored

            return self._copy(stored)

    def get(self, conversation_id: str) -> ConversationSchema:
        """Retrieve an independent copy of a conversation."""

        with self._lock:
            conversation = self._conversations.get(conversation_id)

            if conversation is None:
                raise ConversationNotFoundError("Conversation not found")

            return self._copy(conversation)

    def list_all(self) -> list[ConversationSchema]:
        """Return independent copies of all conversations, newest first."""

        with self._lock:
            conversations = [
                self._copy(conversation)
                for conversation in self._conversations.values()
            ]

        return sorted(
            conversations,
            key=lambda conversation: conversation.created_at,
            reverse=True,
        )

    def update(
        self,
        conversation: ConversationSchema,
    ) -> ConversationSchema:
        """Replace an existing conversation with its updated state."""

        with self._lock:
            conversation_id = conversation.conversation_id

            if conversation_id not in self._conversations:
                raise ConversationNotFoundError("Conversation not found")

            stored = self._copy(conversation)
            self._conversations[conversation_id] = stored

            return self._copy(stored)

    @staticmethod
    def _copy(
        conversation: ConversationSchema,
    ) -> ConversationSchema:
        """Return an independent validated model instance."""

        return ConversationSchema.model_validate(conversation.model_dump())
