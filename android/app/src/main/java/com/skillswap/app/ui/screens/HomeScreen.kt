package com.skillswap.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.skillswap.app.data.model.DashboardResponse
import com.skillswap.app.data.remote.ApiClient
import com.skillswap.app.ui.theme.EmeraldGreen
import com.skillswap.app.ui.theme.IndigoPrimary
import com.skillswap.app.ui.theme.TealSecondary

@Composable
fun HomeScreen(onOpenExplore: () -> Unit, onOpenSessions: () -> Unit) {
    var data by remember { mutableStateOf<DashboardResponse?>(null) }
    var error by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        try {
            data = ApiClient.api.getDashboard()
        } catch (e: Exception) {
            error = e.message
        }
    }

    if (error != null) {
        Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
            Text("Could not load dashboard: $error", color = MaterialTheme.colorScheme.error)
        }
        return
    }

    val dash = data
    if (dash == null) {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            CircularProgressIndicator()
        }
        return
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        item {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        Brush.linearGradient(listOf(IndigoPrimary, TealSecondary)),
                        shape = RoundedCornerShape(18.dp)
                    )
                    .padding(20.dp)
            ) {
                Column {
                    Text(
                        "Hello, ${dash.user.name.substringBefore(" ")}!",
                        color = Color.White,
                        fontSize = 22.sp,
                        fontWeight = FontWeight.Bold
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        "AI Engine: ${dash.aiEngine}",
                        color = Color.White.copy(alpha = 0.85f),
                        fontSize = 12.sp
                    )
                    Spacer(Modifier.height(12.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        StatBadge("Points", "${dash.stats.points}")
                        StatBadge("Sessions", "${dash.stats.completedSessions}")
                        StatBadge("Rating", String.format("%.1f★", dash.stats.avgRating))
                    }
                }
            }
        }

        item {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Top AI Skill Matches", fontWeight = FontWeight.Bold, fontSize = 17.sp)
                TextButton(onClick = onOpenExplore) { Text("View All") }
            }
        }

        items(dash.topMatches) { item ->
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Row(
                    Modifier.padding(14.dp).fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(Modifier.weight(1f)) {
                        Text(item.user.name, fontWeight = FontWeight.Bold)
                        Text(
                            "${item.user.college.ifBlank { item.user.roleType }} • ${if (item.match.isMutual) "Mutual Swap" else "Smart Match"}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                    Surface(
                        color = EmeraldGreen.copy(alpha = 0.14f),
                        shape = RoundedCornerShape(99.dp)
                    ) {
                        Text(
                            "${item.match.score.toInt()}% Match",
                            color = EmeraldGreen,
                            fontWeight = FontWeight.Bold,
                            fontSize = 12.sp,
                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp)
                        )
                    }
                }
            }
        }

        item {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("Upcoming Sessions", fontWeight = FontWeight.Bold, fontSize = 17.sp)
                TextButton(onClick = onOpenSessions) { Text("Manage") }
            }
        }

        items(dash.upcomingSessions) { s ->
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(Modifier.padding(14.dp)) {
                    Text(s.title, fontWeight = FontWeight.Bold)
                    Text(
                        "${s.skillName} • ${s.sessionDate} at ${s.sessionTime} (${s.mode})",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }
}

@Composable
private fun StatBadge(label: String, value: String) {
    Surface(
        color = Color.White.copy(alpha = 0.18f),
        shape = RoundedCornerShape(12.dp)
    ) {
        Column(Modifier.padding(horizontal = 14.dp, vertical = 8.dp)) {
            Text(value, color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp)
            Text(label, color = Color.White.copy(alpha = 0.85f), fontSize = 11.sp)
        }
    }
}
