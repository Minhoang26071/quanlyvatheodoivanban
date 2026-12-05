package com.example.ui

import com.example.data.local.AppraisalEntity
import com.example.data.local.DocumentEntity
import com.example.data.local.LegalDocumentEntity
import com.example.data.local.LegalFileEntity
import com.example.data.local.LegalUnitEntity
import com.example.data.local.PortalAccountEntity
import com.example.data.local.ScanFolderEntity
import com.example.data.local.SyncHistoryEntity
import com.example.data.local.TaskDirectiveEntity
import com.example.data.repository.CrossModuleLink
import com.example.data.repository.LegalSearchDocumentResult
import com.example.domain.parser.TaskComputedStatus

enum class AppTab(val route: String, val label: String, val fullOnly: Boolean) {
    WEB_DOCS("tab_web", "1. Tra cứu VB", true),
    FILE_DOCS("tab_file", "2. Quản lý VB", false),
    APPRAISAL("tab_appraisal", "3. Thẩm định", true),
    TASKS("tab_tasks", "4. Nhắc việc", false),
    QPPL("tab_qppl", "5. VB QPPL", false)
}

enum class QpplSubTab(val label: String) {
    DASHBOARD("Tổng quan"),
    SEARCH("Tra cứu Điều/Khoản"),
    DOCUMENTS("Kho văn bản"),
    TRACKING("Theo dõi hiệu lực"),
    UPLOAD("Nạp & Bóc tách")
}

data class UserSession(
    val username: String,
    val displayName: String,
    val role: String // "full" or "guest"
) {
    val isFull: Boolean get() = role == "full"
}

data class ScannedPendingFile(
    val uriString: String,
    val fileName: String,
    val soHieu: String,
    val donVi: String,
    val ngayBh: String,
    val trichYeu: String,
    val loaiVb: String,
    val selected: Boolean = true
)

data class TaskWithStatus(
    val task: TaskDirectiveEntity,
    val computed: TaskComputedStatus
)

data class WebFilterState(
    val keyword: String = "",
    val account: String = "",
    val donVi: String = "",
    val doMat: String = "Tất cả",
    val trangThai: String = "Tất cả"
)

data class FileFilterState(
    val keyword: String = "",
    val phanLoai: String = "Tất cả",
    val loaiVb: String = "Tất cả",
    val trangThai: String = "Tất cả",
    val onlyCoHan: Boolean = false
)

data class AppraisalFilterState(
    val keyword: String = "",
    val trangThai: String = "Tất cả",
    val roundFilter: String = "Tất cả"
)

data class TaskFilterState(
    val keyword: String = "",
    val statusFilter: String = "Tất cả",
    val cycleFilter: String = "Tất cả"
)

data class QpplSearchState(
    val keyword: String = "",
    val docType: String = "",
    val issuer: String = "",
    val status: String = "",
    val year: String = "",
    val unitType: String = "",
    val hasSearched: Boolean = false,
    val isSearching: Boolean = false,
    val results: List<LegalSearchDocumentResult> = emptyList()
)

data class MainUiState(
    val session: UserSession? = null,
    val activeTab: AppTab = AppTab.FILE_DOCS,
    val webDocs: List<DocumentEntity> = emptyList(),
    val fileDocs: List<DocumentEntity> = emptyList(),
    val allDocs: List<DocumentEntity> = emptyList(),
    val appraisals: List<AppraisalEntity> = emptyList(),
    val tasks: List<TaskWithStatus> = emptyList(),
    val legalDocs: List<LegalDocumentEntity> = emptyList(),
    val legalUnits: List<LegalUnitEntity> = emptyList(),
    val portalAccounts: List<PortalAccountEntity> = emptyList(),
    val scanFolders: List<ScanFolderEntity> = emptyList(),
    val syncHistory: List<SyncHistoryEntity> = emptyList(),
    val settingsMap: Map<String, String> = emptyMap(),

    val webFilter: WebFilterState = WebFilterState(),
    val fileFilter: FileFilterState = FileFilterState(),
    val appraisalFilter: AppraisalFilterState = AppraisalFilterState(),
    val taskFilter: TaskFilterState = TaskFilterState(),

    val qpplSubTab: QpplSubTab = QpplSubTab.DASHBOARD,
    val qpplSearch: QpplSearchState = QpplSearchState(),
    val selectedLegalDoc: LegalDocumentEntity? = null,
    val selectedLegalUnits: List<LegalUnitEntity> = emptyList(),
    val selectedLegalFiles: List<LegalFileEntity> = emptyList(),

    val scannedFiles: List<ScannedPendingFile> = emptyList(),
    val isScanning: Boolean = false,
    val consoleLogs: List<String> = emptyList(),

    val crossLinksTargetCode: String? = null,
    val crossLinks: List<CrossModuleLink> = emptyList(),

    val isSyncingGithub: Boolean = false,
    val lastGithubSyncMessage: String? = null,

    val snackbarMessage: String? = null
) {
    val visibleTabs: List<AppTab>
        get() = if (session?.isFull == true) AppTab.entries else AppTab.entries.filter { !it.fullOnly }
}
