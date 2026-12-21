package com.skillswap.app.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.skillswap.app.data.model.MatchItem
import com.skillswap.app.data.remote.ApiClient
import com.skillswap.app.ui.theme.EmeraldGreen
import com.skillswap.app.ui.theme.IndigoPrimary
import com.skillswap.app.ui.theme.TealSecondary
import kotlinx.coroutines.launch

@Composable
fun ExploreScreen() {
    val scope = rememberCoroutineScope()
    var query by remember { mutableStateOf("") }
    var mutualOnly by remember { mutableStateOf(false) }
    var matches by remember { mutableStateOf<List<MatchItem>>(emptyList()) }
    var engine by remember { mutableStateOf("") }
    var feedback by remember { mutableStateOf<String?>(null) }

    fun load() {
        scope.launch {
            try {
                val res = ApiClient.api.getMatches(q = query, mutualOnly = if (mutualOnly) "1" else "0")
                matches = res.matches
                engine = res.engine
            } catch (e: Exception) {
                feedback = e.message
            }
        }
    }

    LaunchedEffect(Unit) { load() }

    Column(Modifier.fillMaxSize().padding(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                label = { Text("Search skills or peers") },
                modifier = Modifier.weight(1f),
                singleLine = true
            )
            Button(onClick = { load() }) { Text("Go") }
        }
        Spacer(Modifier.height(8.dp))
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
            FilterChip(
                selected = mutualOnly,
                onClick = { mutualOnly = !mutualOnly; load() },
                label = { Text("Mutual Swaps Only") }
            )
            if (engine.isNotBlank()) {
                Text(engine, fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }

        feedback?.let {
            Spacer(Modifier.height(6.dp))
            Text(it, color = TealSecondary, style = MaterialTheme.typography.bodySmall)
        }

        Spacer(Modifier.height(10.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            items(matches) { item ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Column {
                                Text(item.user.name, fontWeight = FontWeight.Bold, fontSize = 16.sp)
                                Text(
                                    "${item.user.roleType} • ${item.user.city.ifBlank { "Global" }}",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Surface(
                                color = if (item.match.score >= 75) EmeraldGreen.copy(alpha = 0.14f) else IndigoPrimary.copy(alpha = 0.12f),
                                shape = RoundedCornerShape(10.dp)
                            ) {
                                Text(
                                    "${item.match.score.toInt()}%",
                                    color = if (item.match.score >= 75) EmeraldGreen else IndigoPrimary,
                                    fontWeight = FontWeight.ExtraBold,
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                                )
                            }
                        }
                        Text(
                            "Teaches: ${item.user.teachSkills.joinToString { it.name }}",
                            style = MaterialTheme.typography.bodySmall,
                            color = IndigoPrimary
                        )
                        Text(
                            "Wants: ${item.user.learnSkills.joinToString { it.name }}",
                            style = MaterialTheme.typography.bodySmall,
                            color = TealSecondary
                        )
                        if (item.match.reasons.isNotEmpty()) {
                            Text(
                                item.match.reasons.first(),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        val status = item.existingRequest?.status
                        if (status == null) {
                            Button(
                                onClick = {
                                    scope.launch {
                                        try {
                                            ApiClient.api.createRequest(
                                                mapOf(
                                                    "receiver_id" to item.user.id,
                                                    "message" to "Hi ${item.user.name.substringBefore(" ")}! Want to swap skills on SkillSwap?"
                                                )
                                            )
                                            feedback = "Swap request sent to ${item.user.name}!"
                                            load()
                                        } catch (e: Exception) {
                                            feedback = e.message
                                        }
                                    }
                                },
                                modifier = Modifier.fillMaxWidth()
                            ) { Text("Send Swap Request") }
                        } else {
                            Text(
                                "Status: ${status.uppercase()}",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 12.sp,
                                color = TealSecondary
                            )
                        }
                    }
                }
            }
        }
    }
}
