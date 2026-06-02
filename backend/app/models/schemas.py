from pydantic import BaseModel, Field


class VoiceOut(BaseModel):
    id: str
    name: str
    gender: str
    locale: str
    color: str
    preview_text: str


class SentenceOut(BaseModel):
    id: str
    text: str
    difficulty: str
    translation: str | None = None
    lang: str = "de"
    custom: bool = False
    available_for_free: bool = False


class SentenceCreate(BaseModel):
    text: str = Field(..., min_length=1)
    difficulty: str | None = None
    translation: str | None = None
    lang: str | None = None
    available_for_free: bool | None = None


class SentenceUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1)
    difficulty: str | None = None
    translation: str | None = None
    lang: str | None = None
    sort_order: int | None = None
    is_active: bool | None = None
    available_for_free: bool | None = None


class SentenceListResponse(BaseModel):
    sentences: list[SentenceOut]
    total: int


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1)
    voice_id: str


class TtsResponse(BaseModel):
    audio_url: str
    offline_mode: bool = False


class WordError(BaseModel):
    expected: str
    heard: str
    type: str


class PhonemeIssue(BaseModel):
    word: str
    expected_phonemes: str
    heard_phonemes: str
    hint: str


class WordAlignmentToken(BaseModel):
    word: str
    heard_word: str | None = None
    status: str  # correct | wrong | missing | extra


class DifficultSound(BaseModel):
    sound_id: str
    name: str
    description: str
    difficulty: str
    present_in_sentence: bool = True
    struggled: bool = False
    example_word: str | None = None
    practice_tip: str


class FeedbackItem(BaseModel):
    category: str  # encouragement | vocabulary | pronunciation | rhythm
    title: str
    message: str
    priority: int = 5


class AnalyzeResponse(BaseModel):
    overall_accuracy: int
    text_accuracy: int
    pronunciation_score: int
    audio_similarity: int
    transcript: str
    expected: str
    word_errors: list[WordError]
    phoneme_issues: list[PhonemeIssue]
    word_alignment: list[WordAlignmentToken] = []
    difficult_sounds: list[DifficultSound] = []
    smart_feedback: list[FeedbackItem] = []
    tips: list[str]
    reference_audio_url: str
    user_audio_url: str
    offline_mode: bool = False


class LogoutResponse(BaseModel):
    message: str
    cache_files_removed: int = 0


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)


class UserOut(BaseModel):
    id: str
    email: str
    username: str
    role: str
    is_approved: bool = False
    plan: str = "free"


class UserAdminOut(BaseModel):
    id: str
    email: str
    username: str
    role: str
    plan: str
    is_active: bool
    is_approved: bool
    created_at: str


class UserListResponse(BaseModel):
    users: list[UserAdminOut]
    total: int
    pending_count: int


class BulkUserActionRequest(BaseModel):
    user_ids: list[str] = Field(..., min_length=1)
    action: str = Field(..., pattern="^(approve|revoke)$")


class BulkUserActionResponse(BaseModel):
    updated: int
    action: str


class UserRoleChangeRequest(BaseModel):
    role: str = Field(..., pattern="^(user|admin)$")


class UserPlanChangeRequest(BaseModel):
    plan: str = Field(..., pattern="^(free|pro)$")


class AdminCreateUserRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="user", pattern="^(user|admin)$")
    plan: str = Field(default="free", pattern="^(free|pro)$")
    is_approved: bool = True


class RegisterResponse(BaseModel):
    message: str
    email: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class HealthResponse(BaseModel):
    status: str
    whisper_loaded: bool
    whisper_model: str
    database_ok: bool = False
    stack: str = "free-local"
    services: list[str] = []
