package com.skillswap.app.data.remote

import com.skillswap.app.BuildConfig
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

object ApiClient {
    @Volatile
    var token: String? = null

    @Volatile
    var baseUrl: String = BuildConfig.DEFAULT_API_URL
        private set

    private var cachedApi: SkillSwapApi? = null

    fun setServerUrl(url: String) {
        val normalized = if (url.endsWith("/")) url else "$url/"
        baseUrl = normalized
        cachedApi = null
    }

    val api: SkillSwapApi
        get() = cachedApi ?: synchronized(this) {
            cachedApi ?: buildApi().also { cachedApi = it }
        }

    private fun buildApi(): SkillSwapApi {
        val authInterceptor = Interceptor { chain ->
            val reqBuilder = chain.request().newBuilder()
            token?.let { reqBuilder.addHeader("Authorization", "Bearer $it") }
            chain.proceed(reqBuilder.build())
        }
        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }
        val client = OkHttpClient.Builder()
            .addInterceptor(authInterceptor)
            .addInterceptor(logging)
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .build()

        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(SkillSwapApi::class.java)
    }
}
