package com.example.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp

private val LightColors = lightColorScheme(
    primary = ForestGreen,
    onPrimary = Color.White,
    primaryContainer = ForestGreenContainer,
    onPrimaryContainer = OnForestGreenContainer,
    secondary = RoyalNavy,
    onSecondary = Color.White,
    secondaryContainer = RoyalNavyContainer,
    onSecondaryContainer = OnRoyalNavyContainer,
    tertiary = AmberGold,
    onTertiary = Color.White,
    tertiaryContainer = AmberGoldContainer,
    onTertiaryContainer = OnAmberGoldContainer,
    error = CrimsonRed,
    onError = Color.White,
    errorContainer = CrimsonContainer,
    onErrorContainer = OnCrimsonContainer,
    background = SurfaceLight,
    onBackground = Color(0xFF101C14),
    surface = SurfaceCardLight,
    onSurface = Color(0xFF101C14),
    surfaceVariant = SurfaceVariantLight,
    onSurfaceVariant = SlateNeutral,
    outline = OutlineLight
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF6EE7A0),
    onPrimary = Color(0xFF00391B),
    primaryContainer = ForestGreen,
    onPrimaryContainer = Color(0xFFD2F1DC),
    secondary = Color(0xFF93C5FD),
    onSecondary = Color(0xFF0A2463),
    secondaryContainer = RoyalNavy,
    onSecondaryContainer = RoyalNavyContainer,
    tertiary = Color(0xFFFBBF24),
    onTertiary = Color(0xFF451A03),
    tertiaryContainer = AmberGold,
    onTertiaryContainer = AmberGoldContainer,
    error = Color(0xFFF87171),
    onError = Color(0xFF7F1D1D),
    errorContainer = CrimsonRed,
    onErrorContainer = CrimsonContainer,
    background = SurfaceDark,
    onBackground = Color(0xFFE6EFE8),
    surface = SurfaceCardDark,
    onSurface = Color(0xFFE6EFE8),
    surfaceVariant = SurfaceVariantDark,
    onSurfaceVariant = Color(0xFFB4C5B9),
    outline = OutlineDark
)

val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(6.dp),
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(14.dp),
    large = RoundedCornerShape(18.dp),
    extraLarge = RoundedCornerShape(24.dp)
)

@Composable
fun QLVanBanTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val context = LocalContext.current
    val colorScheme = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            if (darkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }
        darkTheme -> DarkColors
        else -> LightColors
    }

    MaterialTheme(
        colorScheme = colorScheme,
        typography = AppTypography,
        shapes = AppShapes,
        content = content
    )
}
