package com.skillswap.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import com.skillswap.app.data.local.TokenManager
import com.skillswap.app.data.model.User
import com.skillswap.app.data.remote.ApiClient
import com.skillswap.app.ui.screens.*
import com.skillswap.app.ui.theme.SkillSwapTheme

class MainActivity : ComponentActivity() {
    @OptIn(ExperimentalMaterial3Api::class)
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val tokenManager = TokenManager(this)
        ApiClient.setServerUrl(tokenManager.getServerUrl())
        ApiClient.token = tokenManager.getToken()

        setContent {
            SkillSwapTheme {
                var currentUser by remember { mutableStateOf<User?>(null) }
                var checkingSession by remember { mutableStateOf(tokenManager.getToken() != null) }
                var selectedTab by remember { mutableIntStateOf(0) }
                var activeChatRequestId by remember { mutableStateOf<Int?>(null) }

                LaunchedEffect(Unit) {
                    if (tokenManager.getToken() != null) {
                        runCatching { ApiClient.api.me() }
                            .onSuccess { currentUser = it.user }
                            .onFailure {
                                tokenManager.clearToken()
                                ApiClient.token = null
                            }
                    }
                    checkingSession = false
                }

                if (checkingSession) {
                    Box(Modifier.padding()) {
                        CircularProgressIndicator()
                    }
                } else if (currentUser == null) {
                    AuthScreen(
                        currentServerUrl = tokenManager.getServerUrl(),
                        onServerUrlChange = { url ->
                            tokenManager.saveServerUrl(url)
                            ApiClient.setServerUrl(url)
                        },
                        onAuthenticated = { token, user ->
                            tokenManager.saveToken(token)
                            ApiClient.token = token
                            currentUser = user
                            selectedTab = 0
                        }
                    )
                } else {
                    val user = currentUser!!
                    Scaffold(
                        topBar = {
                            TopAppBar(
                                title = {
                                    Text(
                                        when (selectedTab) {
                                            0 -> "SkillSwap"
                                            1 -> "AI Matches"
                                            2 -> "Swap Requests"
                                            3 -> "Messages"
                                            4 -> "Sessions & Progress"
                                            else -> "Profile & Rewards"
                                        }
                                    )
                                }
                            )
                        },
                        bottomBar = {
                            NavigationBar {
                                NavigationBarItem(
                                    selected = selectedTab == 0,
                                    onClick = { selectedTab = 0 },
                                    icon = { Icon(Icons.Default.Home, contentDescription = "Home") },
                                    label = { Text("Home") }
                                )
                                NavigationBarItem(
                                    selected = selectedTab == 1,
                                    onClick = { selectedTab = 1 },
                                    icon = { Icon(Icons.Default.AutoAwesome, contentDescription = "Match") },
                                    label = { Text("Match") }
                                )
                                NavigationBarItem(
                                    selected = selectedTab == 2,
                                    onClick = { selectedTab = 2 },
                                    icon = { Icon(Icons.Default.SwapHoriz, contentDescription = "Swaps") },
                                    label = { Text("Swaps") }
                                )
                                NavigationBarItem(
                                    selected = selectedTab == 3,
                                    onClick = { selectedTab = 3 },
                                    icon = { Icon(Icons.Default.Chat, contentDescription = "Chat") },
                                    label = { Text("Chat") }
                                )
                                NavigationBarItem(
                                    selected = selectedTab == 4,
                                    onClick = { selectedTab = 4 },
                                    icon = { Icon(Icons.Default.CalendarMonth, contentDescription = "Learn") },
                                    label = { Text("Learn") }
                                )
                                NavigationBarItem(
                                    selected = selectedTab == 5,
                                    onClick = { selectedTab = 5 },
                                    icon = { Icon(Icons.Default.Person, contentDescription = "Me") },
                                    label = { Text("Me") }
                                )
                            }
                        }
                    ) { innerPadding ->
                        Box(Modifier.padding(innerPadding)) {
                            when (selectedTab) {
                                0 -> HomeScreen(
                                    onOpenExplore = { selectedTab = 1 },
                                    onOpenSessions = { selectedTab = 4 }
                                )
                                1 -> ExploreScreen()
                                2 -> RequestsScreen(
                                    currentUserId = user.id,
                                    onOpenChat = { reqId ->
                                        activeChatRequestId = reqId
                                        selectedTab = 3
                                    }
                                )
                                3 -> ChatScreen(
                                    currentUserId = user.id,
                                    initialRequestId = activeChatRequestId
                                )
                                4 -> SessionsProgressScreen()
                                5 -> RewardsProfileScreen(
                                    user = user,
                                    onLogout = {
                                        tokenManager.clearToken()
                                        ApiClient.token = null
                                        currentUser = null
                                    }
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
