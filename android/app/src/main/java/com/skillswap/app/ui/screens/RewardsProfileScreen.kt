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
import androidx.compose.ui.unit.sp
import com.skillswap.app.data.model.CertificatesResponse
import com.skillswap.app.data.model.RewardsResponse
import com.skillswap.app.data.model.User
import com.skillswap.app.data.remote.ApiClient
import com.skillswap.app.ui.theme.IndigoPrimary
import com.skillswap.app.ui.theme.TealSecondary

@Composable
fun RewardsProfileScreen(user: User, onLogout: () -> Unit) {
    var rewards by remember { mutableStateOf<RewardsResponse?>(null) }
    var certs by remember { mutableStateOf<CertificatesResponse?>(null) }

    LaunchedEffect(Unit) {
        runCatching { ApiClient.api.getRewards() }.onSuccess { rewards = it }
        runCatching { ApiClient.api.getCertificates() }.onSuccess { certs = it }
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Card(
                Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color.White)
            ) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(user.name, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                    Text("${user.roleType} • ${user.college.ifBlank { "Open Community" }}", style = MaterialTheme.typography.bodySmall)
                    Text("Career Goal: ${user.careerGoal}", style = MaterialTheme.typography.bodySmall)
                    Spacer(Modifier.height(6.dp))
                    Text("Teaches: ${user.teachSkills.joinToString { it.name }}", color = IndigoPrimary, style = MaterialTheme.typography.bodySmall)
                    Text("Wants to Learn: ${user.learnSkills.joinToString { it.name }}", color = TealSecondary, style = MaterialTheme.typography.bodySmall)
                }
            }
        }

        rewards?.let { r ->
            item {
                Card(
                    Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.White)
                ) {
                    Column(Modifier.padding(16.dp)) {
                        Text("SkillSwap Points: ${r.points} pts (Rank #${r.rank})", fontWeight = FontWeight.Bold)
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Badges unlocked: ${r.badges.count { it.unlocked == 1 }} / ${r.badges.size}",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
            }
            items(r.badges.filter { it.unlocked == 1 }) { b ->
                Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = Color.White)) {
                    Column(Modifier.padding(12.dp)) {
                        Text("🏅 ${b.name}", fontWeight = FontWeight.SemiBold)
                        Text(b.description, style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }

        certs?.certificates?.let { list ->
            item { Text("Participation Certificates (${list.size})", fontWeight = FontWeight.Bold, fontSize = 16.sp) }
            items(list) { c ->
                Card(Modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = Color.White)) {
                    Column(Modifier.padding(12.dp)) {
                        Text(c.skillName, fontWeight = FontWeight.Bold)
                        Text("ID: ${c.certificateCode} • Peer: ${c.issuedByPeer}", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }

        item {
            OutlinedButton(onClick = onLogout, modifier = Modifier.fillMaxWidth()) {
                Text("Sign Out")
            }
        }
    }
}
