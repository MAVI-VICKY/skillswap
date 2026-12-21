package com.skillswap.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val IndigoPrimary = Color(0xFF4F46E5)
val IndigoSoft = Color(0xFFEEF2FF)
val TealSecondary = Color(0xFF0D9488)
val TealSoft = Color(0xFFF0FDFA)
val SurfaceBg = Color(0xFFF4F6FB)
val CardWhite = Color(0xFFFFFFFF)
val TextDark = Color(0xFF0F172A)
val TextMuted = Color(0xFF64748B)
val AmberGold = Color(0xFFF59E0B)
val EmeraldGreen = Color(0xFF10B981)

private val LightColors = lightColorScheme(
    primary = IndigoPrimary,
    onPrimary = Color.White,
    primaryContainer = IndigoSoft,
    secondary = TealSecondary,
    onSecondary = Color.White,
    secondaryContainer = TealSoft,
    background = SurfaceBg,
    surface = CardWhite,
    onBackground = TextDark,
    onSurface = TextDark,
    onSurfaceVariant = TextMuted
)

@Composable
fun SkillSwapTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = LightColors,
        content = content
    )
}
