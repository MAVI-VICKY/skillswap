package com.skillswap.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.skillswap.app.data.model.User
import com.skillswap.app.data.remote.ApiClient
import com.skillswap.app.ui.theme.IndigoPrimary
import com.skillswap.app.ui.theme.TealSecondary
import kotlinx.coroutines.launch

@Composable
fun AuthScreen(
    currentServerUrl: String,
    onServerUrlChange: (String) -> Unit,
    onAuthenticated: (String, User) -> Unit
) {
    val scope = rememberCoroutineScope()
    var isRegister by remember { mutableStateOf(false) }
    var name by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("vignesh@skillswap.app") }
    var password by remember { mutableStateOf("demo123") }
    var college by remember { mutableStateOf("") }
    var serverUrl by remember { mutableStateOf(currentServerUrl) }
    var showServerField by remember { mutableStateOf(false) }
    var loading by remember { mutableStateOf(false) }
    var errorMsg by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .background(MaterialTheme.colorScheme.background)
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .background(Brush.linearGradient(listOf(IndigoPrimary, TealSecondary)))
                .padding(horizontal = 24.dp, vertical = 42.dp)
        ) {
            Column {
                Text(
                    "SkillSwap",
                    color = Color.White,
                    fontSize = 32.sp,
                    fontWeight = FontWeight.ExtraBold
                )
                Spacer(Modifier.height(6.dp))
                Text(
                    "Give One Skill. Learn Another.",
                    color = Color.White.copy(alpha = 0.92f),
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Medium
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    "Open peer-to-peer learning powered by AI matching",
                    color = Color.White.copy(alpha = 0.78f),
                    fontSize = 13.sp
                )
            }
        }

        Card(
            modifier = Modifier
                .padding(18.dp)
                .fillMaxWidth(),
            shape = RoundedCornerShape(20.dp),
            colors = CardDefaults.cardColors(containerColor = Color.White)
        ) {
            Column(modifier = Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = !isRegister,
                        onClick = { isRegister = false; errorMsg = null },
                        label = { Text("Sign In") },
                        modifier = Modifier.weight(1f)
                    )
                    FilterChip(
                        selected = isRegister,
                        onClick = { isRegister = true; errorMsg = null },
                        label = { Text("Create Account") },
                        modifier = Modifier.weight(1f)
                    )
                }

                if (isRegister) {
                    OutlinedTextField(
                        value = name,
                        onValueChange = { name = it },
                        label = { Text("Full Name") },
                        modifier = Modifier.fillMaxWidth(),
                        singleLine = true
                    )
                    OutlinedTextField(
                        value = college,
                        onValueChange = { college = it },
                        label = { Text("College / Organization (Optional)") },
                        modifier = Modifier.fillMaxWidth(),
                        singleLine = true
                    )
                }

                OutlinedTextField(
                    value = email,
                    onValueChange = { email = it },
                    label = { Text("Email") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )

                OutlinedTextField(
                    value = password,
                    onValueChange = { password = it },
                    label = { Text("Password") },
                    visualTransformation = PasswordVisualTransformation(),
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )

                errorMsg?.let {
                    Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }

                Button(
                    onClick = {
                        loading = true
                        errorMsg = null
                        scope.launch {
                            try {
                                onServerUrlChange(serverUrl.trim())
                                val res = if (isRegister) {
                                    ApiClient.api.register(
                                        mapOf(
                                            "name" to name.trim(),
                                            "email" to email.trim(),
                                            "password" to password,
                                            "college" to college.trim()
                                        )
                                    )
                                } else {
                                    ApiClient.api.login(
                                        mapOf("email" to email.trim(), "password" to password)
                                    )
                                }
                                onAuthenticated(res.token, res.user)
                            } catch (e: Exception) {
                                errorMsg = "Connection or auth failed: ${e.message}"
                            } finally {
                                loading = false
                            }
                        }
                    },
                    modifier = Modifier.fillMaxWidth().height(50.dp),
                    enabled = !loading,
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text(if (loading) "Please wait..." else if (isRegister) "Create Free Account" else "Sign In")
                }

                TextButton(
                    onClick = { showServerField = !showServerField },
                    modifier = Modifier.align(Alignment.CenterHorizontally)
                ) {
                    Text(if (showServerField) "Hide Server URL" else "Configure Backend Server URL")
                }

                if (showServerField) {
                    OutlinedTextField(
                        value = serverUrl,
                        onValueChange = { serverUrl = it },
                        label = { Text("Flask API URL (e.g. http://192.168.1.5:5000/)") },
                        modifier = Modifier.fillMaxWidth(),
                        singleLine = true
                    )
                }
            }
        }
    }
}
