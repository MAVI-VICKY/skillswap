package com.skillswap.app.data.model

import com.google.gson.annotations.SerializedName

data class AuthResponse(
    val token: String = "",
    val user: User = User(),
    val error: String? = null
)

data class UserResponse(val user: User = User())

data class User(
    val id: Int = 0,
    val name: String = "",
    val email: String? = null,
    @SerializedName("role_type") val roleType: String = "Student",
    val college: String = "",
    val department: String = "",
    @SerializedName("year_of_study") val yearOfStudy: String = "",
    val city: String = "",
    val bio: String = "",
    @SerializedName("career_goal") val careerGoal: String = "",
    val availability: String = "",
    @SerializedName("preferred_mode") val preferredMode: String = "Both",
    @SerializedName("avatar_color") val avatarColor: String = "#6D28D9",
    @SerializedName("avatar_url") val avatarUrl: String = "",
    val phone: String = "",
    @SerializedName("share_phone") val sharePhone: Int = 1,
    @SerializedName("is_verified") val isVerified: Int = 0,
    val points: Int = 0,
    @SerializedName("avg_rating") val avgRating: Double = 4.5,
    @SerializedName("completed_sessions") val completedSessions: Int = 0,
    @SerializedName("teach_skills") val teachSkills: List<UserSkill> = emptyList(),
    @SerializedName("learn_skills") val learnSkills: List<UserSkill> = emptyList()
)

data class Skill(
    val id: Int = 0,
    val name: String = "",
    val category: String = "",
    val tags: String = ""
)

data class SkillsResponse(
    val skills: List<Skill> = emptyList(),
    val categories: List<String> = emptyList(),
    @SerializedName("career_goals") val careerGoals: List<String> = emptyList()
)

data class UserSkill(
    val id: Int = 0,
    @SerializedName("skill_id") val skillId: Int = 0,
    @SerializedName("skill_type") val skillType: String = "teach",
    val proficiency: String = "Intermediate",
    val description: String = "",
    val name: String = "",
    val category: String = ""
)

data class MatchBreakdown(
    @SerializedName("skill_fit") val skillFit: Int = 0,
    val availability: Int = 0,
    @SerializedName("goal_alignment") val goalAlignment: Int = 0,
    @SerializedName("trust_rating") val trustRating: Int = 0,
    @SerializedName("context_fit") val contextFit: Int = 0
)

data class MatchInfo(
    val score: Double = 0.0,
    @SerializedName("is_mutual") val isMutual: Boolean = false,
    val engine: String = "",
    val breakdown: MatchBreakdown = MatchBreakdown(),
    val reasons: List<String> = emptyList()
)

data class ExistingRequestRef(
    val id: Int = 0,
    val status: String = "",
    val direction: String = ""
)

data class MatchItem(
    val user: User = User(),
    val match: MatchInfo = MatchInfo(),
    @SerializedName("existing_request") val existingRequest: ExistingRequestRef? = null
)

data class MatchesResponse(
    val matches: List<MatchItem> = emptyList(),
    val engine: String = "",
    val total: Int = 0
)

data class DashboardStats(
    val points: Int = 0,
    @SerializedName("completed_sessions") val completedSessions: Int = 0,
    @SerializedName("pending_requests") val pendingRequests: Int = 0,
    @SerializedName("unread_messages") val unreadMessages: Int = 0,
    @SerializedName("badges_unlocked") val badgesUnlocked: Int = 0,
    @SerializedName("avg_rating") val avgRating: Double = 4.5
)

data class DashboardResponse(
    val user: User = User(),
    val stats: DashboardStats = DashboardStats(),
    @SerializedName("top_matches") val topMatches: List<MatchItem> = emptyList(),
    @SerializedName("upcoming_sessions") val upcomingSessions: List<SessionItem> = emptyList(),
    @SerializedName("ai_engine") val aiEngine: String = ""
)

data class ExchangeRequestItem(
    val id: Int = 0,
    @SerializedName("sender_id") val senderId: Int = 0,
    @SerializedName("receiver_id") val receiverId: Int = 0,
    @SerializedName("sender_name") val senderName: String = "",
    @SerializedName("receiver_name") val receiverName: String = "",
    @SerializedName("sender_color") val senderColor: String = "#4F46E5",
    @SerializedName("receiver_color") val receiverColor: String = "#0D9488",
    @SerializedName("teach_skill_name") val teachSkillName: String? = null,
    @SerializedName("learn_skill_name") val learnSkillName: String? = null,
    val message: String = "",
    @SerializedName("match_score") val matchScore: Double = 0.0,
    val status: String = "pending"
)

data class RequestsResponse(
    val incoming: List<ExchangeRequestItem> = emptyList(),
    val sent: List<ExchangeRequestItem> = emptyList(),
    val accepted: List<ExchangeRequestItem> = emptyList()
)

data class ChatThread(
    @SerializedName("request_id") val requestId: Int = 0,
    @SerializedName("peer_id") val peerId: Int = 0,
    @SerializedName("peer_name") val peerName: String = "",
    @SerializedName("peer_color") val peerColor: String = "#4F46E5",
    @SerializedName("peer_phone") val peerPhone: String = "",
    @SerializedName("meeting_id") val meetingId: String = "",
    @SerializedName("meeting_page_url") val meetingPageUrl: String = "",
    @SerializedName("call_room_url") val callRoomUrl: String = "",
    @SerializedName("direct_room_url") val directRoomUrl: String = "",
    @SerializedName("teach_skill_name") val teachSkillName: String? = null,
    @SerializedName("learn_skill_name") val learnSkillName: String? = null,
    @SerializedName("last_message") val lastMessage: String? = null,
    @SerializedName("unread_count") val unreadCount: Int = 0
)

data class ChatsResponse(val chats: List<ChatThread> = emptyList())

data class ChatMessage(
    val id: Int = 0,
    @SerializedName("request_id") val requestId: Int = 0,
    @SerializedName("sender_id") val senderId: Int = 0,
    @SerializedName("sender_name") val senderName: String = "",
    val content: String = "",
    @SerializedName("msg_type") val msgType: String = "text",
    @SerializedName("attachment_path") val attachmentPath: String = "",
    @SerializedName("attachment_name") val attachmentName: String = "",
    @SerializedName("is_read") val isRead: Int = 0,
    @SerializedName("is_edited") val isEdited: Int = 0,
    @SerializedName("is_pinned") val isPinned: Int = 0,
    @SerializedName("is_starred") val isStarred: Int = 0,
    @SerializedName("is_forwarded") val isForwarded: Int = 0,
    @SerializedName("created_at") val createdAt: String = ""
)

data class MessagesResponse(val messages: List<ChatMessage> = emptyList())

data class SessionItem(
    val id: Int = 0,
    @SerializedName("request_id") val requestId: Int? = null,
    @SerializedName("teacher_id") val teacherId: Int = 0,
    @SerializedName("learner_id") val learnerId: Int = 0,
    @SerializedName("teacher_name") val teacherName: String = "",
    @SerializedName("learner_name") val learnerName: String = "",
    @SerializedName("teacher_phone") val teacherPhone: String = "",
    @SerializedName("learner_phone") val learnerPhone: String = "",
    @SerializedName("skill_name") val skillName: String = "",
    val title: String = "",
    @SerializedName("session_date") val sessionDate: String = "",
    @SerializedName("session_time") val sessionTime: String = "",
    @SerializedName("duration_minutes") val durationMinutes: Int = 60,
    val mode: String = "Online",
    @SerializedName("location_or_link") val locationOrLink: String = "",
    val status: String = "scheduled"
)

data class SessionsResponse(val sessions: List<SessionItem> = emptyList())

data class ProgressTopic(
    val id: Int = 0,
    @SerializedName("skill_id") val skillId: Int = 0,
    @SerializedName("topic_name") val topicName: String = "",
    val percent: Int = 0,
    @SerializedName("is_completed") val isCompleted: Int = 0
)

data class ProgressGroup(
    @SerializedName("skill_id") val skillId: Int = 0,
    @SerializedName("skill_name") val skillName: String = "",
    @SerializedName("overall_percent") val overallPercent: Int = 0,
    val topics: List<ProgressTopic> = emptyList()
)

data class ProgressResponse(val groups: List<ProgressGroup> = emptyList())

data class BadgeItem(
    val code: String = "",
    val name: String = "",
    val description: String = "",
    val unlocked: Int = 0
)

data class PointTx(
    val points: Int = 0,
    val reason: String = "",
    @SerializedName("created_at") val createdAt: String = ""
)

data class RewardsResponse(
    val points: Int = 0,
    val rank: Int = 1,
    val badges: List<BadgeItem> = emptyList(),
    val transactions: List<PointTx> = emptyList()
)

data class CertificateItem(
    @SerializedName("certificate_code") val certificateCode: String = "",
    @SerializedName("skill_name") val skillName: String = "",
    @SerializedName("issued_by_peer") val issuedByPeer: String = "",
    @SerializedName("issued_at") val issuedAt: String = ""
)

data class EligibleSkill(
    @SerializedName("skill_id") val skillId: Int = 0,
    @SerializedName("skill_name") val skillName: String = ""
)

data class CertificatesResponse(
    val certificates: List<CertificateItem> = emptyList(),
    @SerializedName("eligible_skills") val eligibleSkills: List<EligibleSkill> = emptyList()
)

data class LeaderboardEntry(
    val rank: Int = 0,
    val name: String = "",
    val college: String = "",
    val points: Int = 0,
    @SerializedName("avg_rating") val avgRating: Double = 4.5
)

data class LeaderboardResponse(val leaderboard: List<LeaderboardEntry> = emptyList())

data class SkillGapAnalysis(
    @SerializedName("target_role") val targetRole: String = "",
    @SerializedName("readiness_percent") val readinessPercent: Int = 0,
    @SerializedName("matched_skills") val matchedSkills: List<String> = emptyList(),
    @SerializedName("missing_skills") val missingSkills: List<String> = emptyList()
)

data class SkillGapResponse(val analysis: SkillGapAnalysis = SkillGapAnalysis())
