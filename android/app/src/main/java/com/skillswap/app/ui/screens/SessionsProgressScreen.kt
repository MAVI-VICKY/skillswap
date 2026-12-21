package com.skillswap.app.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.skillswap.app.data.model.ProgressGroup
import com.skillswap.app.data.model.SessionItem
import com.skillswap.app.data.remote.ApiClient
import kotlinx.coroutines.launch

@Composable
fun SessionsProgressScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var tab by remember { mutableIntStateOf(0) }
    var sessions by remember { mutableStateOf<List<SessionItem>>(emptyList()) }
    var progressGroups by remember { mutableStateOf<List<ProgressGroup>>(emptyList()) }

    fun load() {
        scope.launch {
            runCatching { ApiClient.api.getSessions() }.onSuccess { sessions = it.sessions }
            runCatching { ApiClient.api.getProgress() }.onSuccess { progressGroups = it.groups }
        }
    }

    LaunchedEffect(Unit) { load() }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        TabRow(selectedTabIndex = tab) {
            Tab(selected = tab == 0, onClick = { tab = 0 }, text = { Text("Sessions (${sessions.size})") })
            Tab(selected = tab == 1, onClick = { tab = 1 }, text = { Text("Progress (${progressGroups.size})") })
        }
        Spacer(Modifier.height(12.dp))
        if (tab == 0) {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(sessions) { s ->
                    Card(
                        Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(14.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White)
                    ) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(s.title, fontWeight = FontWeight.Bold)
                            Text("${s.skillName} • ${s.sessionDate} ${s.sessionTime} (${s.mode})", style = MaterialTheme.typography.bodySmall)
                            Text("Status: ${s.status.uppercase()}", style = MaterialTheme.typography.labelSmall)
                            if (s.status == "scheduled") {
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    if (s.mode == "Phone Call" || s.mode == "Online") {
                                        OutlinedButton(onClick = {
                                            val phone = s.learnerPhone.ifBlank { s.teacherPhone }.filter { it.isDigit() || it == '+' }
                                            if (phone.isNotEmpty()) {
                                                context.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:$phone")))
                                            } else if (s.locationOrLink.startsWith("http")) {
                                                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(s.locationOrLink)))
                                            }
                                        }) { Text("Call") }
                                    }
                                    Button(onClick = {
                                        scope.launch {
                                            runCatching { ApiClient.api.updateSessionStatus(s.id, mapOf("status" to "completed")) }
                                            load()
                                        }
                                    }) { Text("Mark Completed (+50 pts)") }
                                }
                            }
                        }
                    }
                }
            }
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                items(progressGroups) { g ->
                    Card(
                        Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(14.dp),
                        colors = CardDefaults.cardColors(containerColor = Color.White)
                    ) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(g.skillName, fontWeight = FontWeight.Bold)
                                Text("${g.overallPercent}%", fontWeight = FontWeight.Bold)
                            }
                            LinearProgressIndicator(
                                progress = { g.overallPercent / 100f },
                                modifier = Modifier.fillMaxWidth()
                            )
                            g.topics.forEach { t ->
                                Text("• ${t.topicName}: ${t.percent}%", style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }
            }
        }
    }
}
