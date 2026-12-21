package com.skillswap.app.data.local

import android.content.Context
import com.skillswap.app.BuildConfig

class TokenManager(context: Context) {
    private val prefs = context.getSharedPreferences("skillswap_prefs", Context.MODE_PRIVATE)

    fun saveToken(token: String) = prefs.edit().putString("auth_token", token).apply()
    fun getToken(): String? = prefs.getString("auth_token", null)
    fun clearToken() = prefs.edit().remove("auth_token").apply()

    fun saveServerUrl(url: String) = prefs.edit().putString("server_url", url).apply()
    fun getServerUrl(): String = prefs.getString("server_url", BuildConfig.DEFAULT_API_URL) ?: BuildConfig.DEFAULT_API_URL
}
