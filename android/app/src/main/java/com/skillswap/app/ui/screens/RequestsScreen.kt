package com.skillswap.app.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.skillswap.app.data.model.ExchangeRequestItem
import com.skillswap.app.data.remote.ApiClient
import kotlinx.coroutines.launch

@Composable
fun RequestsScreen(currentUserId: Int, onOpenChat: (Int) -> Unit) {
    val scope = rememberCoroutineScope()
    var tab by remember { mutableIntStateOf(0) }
    var incoming by remember { mutableStateOf<List<ExchangeRequestItem>>(emptyList()) }
    var sent by remember { mutableStateOf<List<ExchangeRequestItem>>(emptyList()) }
    var accepted by remember { mutableStateOf<List<ExchangeRequestItem>>(emptyList()) }

    fun load() {
        scope.launch {
            runCatching { ApiClient.api.getRequests() }.onSuccess {
                incoming = it.incoming
                sent = it.sent
                accepted = it.accepted
            }
        }
    }

    LaunchedEffect(Unit) { load() }

    val list = when (tab) {
        0 -> incoming
        1 -> sent
        else -> accepted
    }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        TabRow(selectedTabIndex = tab) {
            Tab(selected = tab == 0, onClick = { tab = 0 }, text = { Text("Incoming (${incoming.size})") })
            Tab(selected = tab == 1, onClick = { tab = 1 }, text = { Text("Sent (${sent.size})") })
            Tab(selected = tab == 2, onClick = { tab = 2 }, text = { Text("Active (${accepted.size})") })
        }
        Spacer(Modifier.height(12.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(list) { req ->
                val isIncoming = req.receiverId == currentUserId
                val peerName = if (isIncoming) req.senderName else req.receiverName
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text("$peerName • ${req.matchScore.toInt()}% match", fontWeight = FontWeight.Bold)
                        Text(req.message, style = MaterialTheme.typography.bodySmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (req.status == "pending" && isIncoming) {
                                Button(onClick = {
                                    scope.launch {
                                        runCatching { ApiClient.api.respondRequest(req.id, mapOf("action" to "accept")) }
                                        load()
                                    }
                                }) { Text("Accept") }
                                OutlinedButton(onClick = {
                                    scope.launch {
                                        runCatching { ApiClient.api.respondRequest(req.id, mapOf("action" to "reject")) }
                                        load()
                                    }
                                }) { Text("Decline") }
                            } else if (req.status == "accepted") {
                                Button(onClick = { onOpenChat(req.id) }) { Text("Open Chat") }
                            }
                        }
                    }
                }
            }
        }
    }
}
