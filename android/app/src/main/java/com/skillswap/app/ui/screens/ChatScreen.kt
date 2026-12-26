package com.skillswap.app.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.skillswap.app.data.model.ChatMessage
import com.skillswap.app.data.model.ChatThread
import com.skillswap.app.data.remote.ApiClient
import com.skillswap.app.ui.theme.IndigoPrimary
import com.skillswap.app.ui.theme.TealSecondary
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@Composable
fun ChatScreen(currentUserId: Int, initialRequestId: Int? = null) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var threads by remember { mutableStateOf<List<ChatThread>>(emptyList()) }
    var activeReqId by remember { mutableStateOf(initialRequestId) }
    var messages by remember { mutableStateOf<List<ChatMessage>>(emptyList()) }
    var draft by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        runCatching { ApiClient.api.getChats() }.onSuccess {
            threads = it.chats
            if (activeReqId == null && it.chats.isNotEmpty()) {
                activeReqId = it.chats.first().requestId
            }
        }
    }

    LaunchedEffect(activeReqId) {
        val reqId = activeReqId ?: return@LaunchedEffect
        while (true) {
            runCatching { ApiClient.api.getMessages(reqId) }.onSuccess {
                messages = it.messages
            }
            delay(4000)
        }
    }

    if (threads.isEmpty()) {
        Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
            Text("Accept a skill exchange request to start chatting!")
        }
        return
    }

    Column(Modifier.fillMaxSize()) {
        // Horizontal thread selector + Call button
        val activeThread = threads.firstOrNull { it.requestId == activeReqId }
        Row(
            Modifier.fillMaxWidth().background(Color.White).padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                threads.forEach { t ->
                    FilterChip(
                        selected = t.requestId == activeReqId,
                        onClick = { activeReqId = t.requestId },
                        label = { Text(t.peerName.substringBefore(" ")) }
                    )
                }
            }
            if (activeThread != null) {
                Button(
                    colors = ButtonDefaults.buttonColors(containerColor = TealSecondary),
                    onClick = {
                        val meetUrl = when {
                            activeThread.meetingPageUrl.startsWith("/") ->
                                ApiClient.baseUrl.trimEnd('/') + activeThread.meetingPageUrl
                            activeThread.directRoomUrl.isNotBlank() -> activeThread.directRoomUrl
                            else -> activeThread.callRoomUrl
                        }
                        if (meetUrl.isNotBlank()) {
                            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(meetUrl)))
                        } else {
                            val digits = activeThread.peerPhone.filter { it.isDigit() || it == '+' }
                            if (digits.isNotEmpty()) {
                                context.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:$digits")))
                            }
                        }
                    }
                ) { Text("Meet") }
            }
        }
        HorizontalDivider()

        LazyColumn(
            modifier = Modifier.weight(1f).fillMaxWidth().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(messages) { m ->
                val isMe = m.senderId == currentUserId
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = if (isMe) Arrangement.End else Arrangement.Start
                ) {
                    Surface(
                        color = if (isMe) IndigoPrimary else Color.White,
                        shape = RoundedCornerShape(14.dp),
                        tonalElevation = 1.dp,
                        modifier = Modifier.widthIn(max = 280.dp)
                    ) {
                        Column(Modifier.padding(12.dp)) {
                            Text(
                                if (m.msgType == "voice") "🎙️ ${m.content.ifBlank { "Voice message" }}" else m.content,
                                color = if (isMe) Color.White else MaterialTheme.colorScheme.onSurface
                            )
                            if (m.msgType == "voice" && m.attachmentPath.isNotBlank()) {
                                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                    TextButton(
                                        onClick = {
                                            val url = if (m.attachmentPath.startsWith("/"))
                                                ApiClient.baseUrl.trimEnd('/') + m.attachmentPath
                                            else m.attachmentPath
                                            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                                        },
                                        contentPadding = PaddingValues(0.dp)
                                    ) {
                                        Text(
                                            "Play Voice ▶",
                                            color = if (isMe) Color.White else IndigoPrimary
                                        )
                                    }
                                    if (isMe) {
                                        TextButton(
                                            onClick = {
                                                scope.launch {
                                                    runCatching {
                                                        ApiClient.api.deleteMessageForEveryone(m.requestId, m.id)
                                                    }
                                                    runCatching {
                                                        ApiClient.api.getMessages(m.requestId)
                                                    }.onSuccess { messages = it.messages }
                                                }
                                            },
                                            contentPadding = PaddingValues(0.dp)
                                        ) {
                                            Text("Delete for all", color = Color(0xFFFCA5A5))
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        Row(
            Modifier.fillMaxWidth().background(Color.White).padding(10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            OutlinedTextField(
                value = draft,
                onValueChange = { draft = it },
                placeholder = { Text("Type message...") },
                modifier = Modifier.weight(1f),
                singleLine = true
            )
            Button(
                onClick = {
                    val reqId = activeReqId ?: return@Button
                    val text = draft.trim()
                    if (text.isEmpty()) return@Button
                    draft = ""
                    scope.launch {
                        runCatching { ApiClient.api.sendMessage(reqId, mapOf("content" to text)) }
                        runCatching { ApiClient.api.getMessages(reqId) }.onSuccess { messages = it.messages }
                    }
                }
            ) { Text("Send") }
        }
    }
}
