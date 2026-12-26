package com.skillswap.app.data.remote

import com.skillswap.app.data.model.*
import retrofit2.http.*

interface SkillSwapApi {
    @POST("api/auth/login")
    suspend fun login(@Body body: Map<String, String>): AuthResponse

    @POST("api/auth/register")
    suspend fun register(@Body body: Map<String, String>): AuthResponse

    @GET("api/auth/me")
    suspend fun me(): UserResponse

    @GET("api/dashboard")
    suspend fun getDashboard(): DashboardResponse

    @GET("api/skills")
    suspend fun getSkills(): SkillsResponse

    @POST("api/profile/skills")
    suspend fun addProfileSkill(@Body body: Map<String, Any>): UserResponse

    @DELETE("api/profile/skills/{id}")
    suspend fun deleteProfileSkill(@Path("id") id: Int): UserResponse

    @GET("api/matches")
    suspend fun getMatches(
        @Query("q") q: String = "",
        @Query("mutual_only") mutualOnly: String = "0"
    ): MatchesResponse

    @GET("api/ai/skill-gap")
    suspend fun getSkillGap(): SkillGapResponse

    @GET("api/requests")
    suspend fun getRequests(): RequestsResponse

    @POST("api/requests")
    suspend fun createRequest(@Body body: Map<String, Any>): Map<String, Any>

    @POST("api/requests/{id}/respond")
    suspend fun respondRequest(
        @Path("id") id: Int,
        @Body body: Map<String, String>
    ): Map<String, Any>

    @GET("api/chats")
    suspend fun getChats(): ChatsResponse

    @GET("api/chats/{requestId}/messages")
    suspend fun getMessages(@Path("requestId") requestId: Int): MessagesResponse

    @POST("api/chats/{requestId}/messages")
    suspend fun sendMessage(
        @Path("requestId") requestId: Int,
        @Body body: Map<String, String>
    ): Map<String, Any>

    @DELETE("api/chats/{requestId}/messages/{messageId}")
    suspend fun deleteMessageForEveryone(
        @Path("requestId") requestId: Int,
        @Path("messageId") messageId: Int
    ): Map<String, Any>

    @GET("api/sessions")
    suspend fun getSessions(): SessionsResponse

    @POST("api/sessions")
    suspend fun createSession(@Body body: Map<String, Any>): Map<String, Any>

    @POST("api/sessions/{id}/status")
    suspend fun updateSessionStatus(
        @Path("id") id: Int,
        @Body body: Map<String, String>
    ): Map<String, Any>

    @GET("api/progress")
    suspend fun getProgress(): ProgressResponse

    @PUT("api/progress/{id}")
    suspend fun updateProgress(
        @Path("id") id: Int,
        @Body body: Map<String, Int>
    ): Map<String, Any>

    @GET("api/rewards")
    suspend fun getRewards(): RewardsResponse

    @GET("api/leaderboard")
    suspend fun getLeaderboard(): LeaderboardResponse

    @GET("api/certificates")
    suspend fun getCertificates(): CertificatesResponse

    @POST("api/certificates/generate")
    suspend fun generateCertificate(@Body body: Map<String, Int>): Map<String, Any>
}
