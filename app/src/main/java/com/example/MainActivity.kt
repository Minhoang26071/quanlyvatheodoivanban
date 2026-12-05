package com.example

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.Balance
import androidx.compose.material.icons.filled.CloudDownload
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Gavel
import androidx.compose.material.icons.filled.Language
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.windowsizeclass.ExperimentalMaterial3WindowSizeClassApi
import androidx.compose.material3.windowsizeclass.WindowWidthSizeClass
import androidx.compose.material3.windowsizeclass.calculateWindowSizeClass
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.data.sync.GitHubDatabaseSync
import com.example.ui.AppTab
import com.example.ui.MainUiState
import com.example.ui.MainViewModel
import com.example.ui.components.CrossModuleLinksDialog
import com.example.ui.components.GitHubSyncDialog
import com.example.ui.screens.AppraisalScreen
import com.example.ui.screens.FileDocsScreen
import com.example.ui.screens.LoginScreen
import com.example.ui.screens.QpplScreen
import com.example.ui.screens.TasksScreen
import com.example.ui.screens.WebDocsScreen
import com.example.ui.theme.QLVanBanTheme

class MainActivity : ComponentActivity() {

    private val viewModel: MainViewModel by viewModels()

    @OptIn(ExperimentalMaterial3WindowSizeClassApi::class)
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val windowSizeClass = calculateWindowSizeClass(this)
            val uiState by viewModel.uiState.collectAsStateWithLifecycle()

            QLVanBanTheme {
                if (uiState.session == null) {
                    LoginScreen(
                        onLogin = { u, p -> viewModel.login(u, p) }
                    )
                } else {
                    MainAppShell(
                        uiState = uiState,
                        isExpandedWidth = windowSizeClass.widthSizeClass == WindowWidthSizeClass.Expanded,
                        viewModel = viewModel
                    )
                }
            }
        }
    }
}

@Composable
private fun MainAppShell(
    uiState: MainUiState,
    isExpandedWidth: Boolean,
    viewModel: MainViewModel
) {
    val snackbarHostState = remember { SnackbarHostState() }
    val session = uiState.session ?: return
    var showGithubDialog by remember { mutableStateOf(false) }

    val dbFilePicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            viewModel.importLocalDbUri(uri)
            showGithubDialog = false
        }
    }

    LaunchedEffect(uiState.snackbarMessage) {
        val msg = uiState.snackbarMessage
        if (msg != null) {
            snackbarHostState.showSnackbar(msg)
            viewModel.consumeMessage()
        }
    }

    BackHandler(enabled = uiState.selectedLegalDoc != null || uiState.activeTab != AppTab.FILE_DOCS) {
        if (uiState.selectedLegalDoc != null) {
            viewModel.closeLegalDocument()
        } else {
            viewModel.selectTab(AppTab.FILE_DOCS)
        }
    }

    if (uiState.crossLinksTargetCode != null) {
        CrossModuleLinksDialog(
            targetCode = uiState.crossLinksTargetCode,
            links = uiState.crossLinks,
            onDismiss = { viewModel.dismissCrossLinks() }
        )
    }

    if (showGithubDialog) {
        GitHubSyncDialog(
            initialUrl = uiState.settingsMap["github_db_url"] ?: GitHubDatabaseSync.DEFAULT_GITHUB_DB_URL,
            isSyncing = uiState.isSyncingGithub,
            lastStatusMsg = uiState.lastGithubSyncMessage,
            onSyncGithub = { url, token -> viewModel.syncFromGitHubDb(url, token, silent = false) },
            onPickLocalDb = { dbFilePicker.launch(arrayOf("*/*")) },
            onDismiss = { showGithubDialog = false }
        )
    }

    val tabIcon: (AppTab) -> androidx.compose.ui.graphics.vector.ImageVector = { tab ->
        when (tab) {
            AppTab.WEB_DOCS -> Icons.Default.Language
            AppTab.FILE_DOCS -> Icons.Default.Description
            AppTab.APPRAISAL -> Icons.Default.Gavel
            AppTab.TASKS -> Icons.Default.NotificationsActive
            AppTab.QPPL -> Icons.Default.Balance
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) },
        topBar = {
            // Slim institutional status strip: no repeated tab title at the top
            Surface(
                color = MaterialTheme.colorScheme.primary,
                contentColor = Color.White
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .statusBarsPadding()
                        .height(40.dp)
                        .padding(horizontal = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = "${session.displayName} • ${uiState.allDocs.size} VB • ${uiState.tasks.size} Việc • ${uiState.legalDocs.size} QPPL",
                        style = MaterialTheme.typography.labelMedium.copy(fontSize = 11.5.sp),
                        color = Color(0xFFE5F6EB),
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Surface(
                            color = Color.White.copy(alpha = 0.16f),
                            shape = RoundedCornerShape(7.dp),
                            modifier = Modifier
                                .height(28.dp)
                                .clickable { showGithubDialog = true }
                                .testTag("github_sync_button")
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                if (uiState.isSyncingGithub) {
                                    CircularProgressIndicator(
                                        modifier = Modifier.size(13.dp),
                                        color = Color.White,
                                        strokeWidth = 1.8.dp
                                    )
                                } else {
                                    Icon(
                                        imageVector = Icons.Default.CloudDownload,
                                        contentDescription = "Đồng bộ database.db từ GitHub",
                                        tint = Color.White,
                                        modifier = Modifier.size(14.dp)
                                    )
                                }
                                Text(
                                    text = "GitHub DB",
                                    style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.5.sp),
                                    color = Color.White,
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                        }

                        Surface(
                            color = Color.White.copy(alpha = 0.12f),
                            shape = RoundedCornerShape(7.dp),
                            modifier = Modifier
                                .size(28.dp)
                                .clickable { viewModel.logout() }
                                .testTag("logout_button")
                        ) {
                            Box(contentAlignment = Alignment.Center) {
                                Icon(
                                    imageVector = Icons.AutoMirrored.Filled.Logout,
                                    contentDescription = "Đăng xuất",
                                    tint = Color.White,
                                    modifier = Modifier.size(15.dp)
                                )
                            }
                        }
                    }
                }
            }
        },
        bottomBar = {
            if (!isExpandedWidth) {
                NavigationBar(
                    modifier = Modifier.height(64.dp),
                    tonalElevation = 2.dp
                ) {
                    uiState.visibleTabs.forEach { tab ->
                        NavigationBarItem(
                            selected = uiState.activeTab == tab,
                            onClick = { viewModel.selectTab(tab) },
                            icon = {
                                Icon(
                                    imageVector = tabIcon(tab),
                                    contentDescription = tab.label,
                                    modifier = Modifier.size(20.dp)
                                )
                            },
                            label = {
                                Text(
                                    text = tab.label.substringAfter(". "),
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.sp)
                                )
                            },
                            modifier = Modifier.testTag("nav_${tab.route}")
                        )
                    }
                }
            }
        }
    ) { innerPadding ->
        Row(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        ) {
            if (isExpandedWidth) {
                NavigationRail(
                    modifier = Modifier.fillMaxHeight()
                ) {
                    Spacer(Modifier.size(8.dp))
                    uiState.visibleTabs.forEach { tab ->
                        NavigationRailItem(
                            selected = uiState.activeTab == tab,
                            onClick = { viewModel.selectTab(tab) },
                            icon = { Icon(tabIcon(tab), contentDescription = tab.label) },
                            label = {
                                Text(
                                    text = tab.label.substringAfter(". "),
                                    maxLines = 1
                                )
                            },
                            modifier = Modifier.testTag("rail_${tab.route}")
                        )
                    }
                }
            }

            Box(modifier = Modifier.weight(1f).fillMaxSize()) {
                when (uiState.activeTab) {
                    AppTab.WEB_DOCS -> WebDocsScreen(uiState = uiState, viewModel = viewModel)
                    AppTab.FILE_DOCS -> FileDocsScreen(uiState = uiState, viewModel = viewModel)
                    AppTab.APPRAISAL -> AppraisalScreen(uiState = uiState, viewModel = viewModel)
                    AppTab.TASKS -> TasksScreen(uiState = uiState, viewModel = viewModel)
                    AppTab.QPPL -> QpplScreen(uiState = uiState, viewModel = viewModel)
                }
            }
        }
    }
}
