package com.example.ui

import android.app.Application
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.documentfile.provider.DocumentFile
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.example.DocManagerApp
import com.example.data.local.AppraisalEntity
import com.example.data.local.DocumentEntity
import com.example.data.local.LegalDocumentEntity
import com.example.data.local.LegalFileEntity
import com.example.data.local.LegalUnitEntity
import com.example.data.local.PortalAccountEntity
import com.example.data.local.ScanFolderEntity
import com.example.data.local.SyncHistoryEntity
import com.example.data.local.TaskDirectiveEntity
import com.example.data.repository.AppRepository
import com.example.data.sync.GitHubDatabaseSync
import com.example.data.sync.GitHubDownloadResult
import com.example.domain.export.CsvExporter
import com.example.domain.parser.DocParser
import com.example.domain.parser.LegalParser
import com.example.domain.parser.MindmapSvgGenerator
import com.example.domain.parser.TaskStatusEngine
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

class MainViewModel(application: Application) : AndroidViewModel(application) {

    private val repo: AppRepository = (application as DocManagerApp).repository
    private val context get() = getApplication<Application>()

    private val _session = MutableStateFlow<UserSession?>(null)
    private val _activeTab = MutableStateFlow(AppTab.FILE_DOCS)
    private val _webFilter = MutableStateFlow(WebFilterState())
    private val _fileFilter = MutableStateFlow(FileFilterState())
    private val _appraisalFilter = MutableStateFlow(AppraisalFilterState())
    private val _taskFilter = MutableStateFlow(TaskFilterState())
    private val _qpplSubTab = MutableStateFlow(QpplSubTab.DASHBOARD)
    private val _qpplSearch = MutableStateFlow(QpplSearchState())
    private val _selectedLegalDocId = MutableStateFlow<Long?>(null)
    private val _scannedFiles = MutableStateFlow<List<ScannedPendingFile>>(emptyList())
    private val _isScanning = MutableStateFlow(false)
    private val _consoleLogs = MutableStateFlow(
        listOf("[Hệ thống] Sẵn sàng. Dữ liệu Room offline đã được nạp.")
    )
    private val _crossLinks = MutableStateFlow<Pair<String?, List<com.example.data.repository.CrossModuleLink>>>(null to emptyList())
    private val _isSyncingGithub = MutableStateFlow(false)
    private val _lastGithubSyncMessage = MutableStateFlow<String?>(null)
    private val _snackbar = MutableStateFlow<String?>(null)

    init {
        syncFromGitHubDb(silent = true)
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    private val selectedDocFlow = _selectedLegalDocId.flatMapLatest { docId ->
        if (docId == null) flowOf(Triple<LegalDocumentEntity?, List<LegalUnitEntity>, List<LegalFileEntity>>(null, emptyList(), emptyList()))
        else combine(
            repo.observeAllLegalDocs(),
            repo.observeLegalUnitsForDoc(docId),
            repo.observeLegalFilesForDoc(docId)
        ) { docs, units, files ->
            Triple(docs.firstOrNull { it.id == docId }, units, files)
        }
    }

    private data class CoreDbSnapshot(
        val allDocs: List<DocumentEntity>,
        val appraisals: List<AppraisalEntity>,
        val tasks: List<TaskWithStatus>,
        val legalDocs: List<LegalDocumentEntity>,
        val legalUnits: List<LegalUnitEntity>,
        val accounts: List<PortalAccountEntity>,
        val folders: List<ScanFolderEntity>,
        val history: List<SyncHistoryEntity>,
        val settings: Map<String, String>
    )

    private val coreSnapshotFlow = combine(
        repo.observeAllDocuments(),
        repo.observeAllAppraisals(),
        repo.observeAllTasks(),
        repo.observeAllLegalDocs(),
        repo.observeAllLegalUnits()
    ) { docs, appraisals, tasks, legalDocs, legalUnits ->
        listOf(docs, appraisals, tasks, legalDocs, legalUnits)
    }.combine(
        combine(
            repo.observeAccounts(),
            repo.observeScanFolders(),
            repo.observeSyncHistory(),
            repo.observeSettings()
        ) { accounts, folders, history, settings ->
            listOf(accounts, folders, history, settings)
        }
    ) { left, right ->
        @Suppress("UNCHECKED_CAST")
        val allDocs = left[0] as List<DocumentEntity>
        @Suppress("UNCHECKED_CAST")
        val appraisals = left[1] as List<AppraisalEntity>
        @Suppress("UNCHECKED_CAST")
        val rawTasks = left[2] as List<TaskDirectiveEntity>
        @Suppress("UNCHECKED_CAST")
        val legalDocs = left[3] as List<LegalDocumentEntity>
        @Suppress("UNCHECKED_CAST")
        val legalUnits = left[4] as List<LegalUnitEntity>
        @Suppress("UNCHECKED_CAST")
        val accounts = right[0] as List<PortalAccountEntity>
        @Suppress("UNCHECKED_CAST")
        val folders = right[1] as List<ScanFolderEntity>
        @Suppress("UNCHECKED_CAST")
        val history = right[2] as List<SyncHistoryEntity>
        @Suppress("UNCHECKED_CAST")
        val settingsList = right[3] as List<com.example.data.local.AppSettingEntity>

        CoreDbSnapshot(
            allDocs = allDocs,
            appraisals = appraisals,
            tasks = rawTasks.map { t ->
                TaskWithStatus(t, TaskStatusEngine.computeStatus(t.thoi_han, t.tien_do, t.chu_ky))
            },
            legalDocs = legalDocs,
            legalUnits = legalUnits,
            accounts = accounts,
            folders = folders,
            history = history,
            settings = settingsList.associate { it.key to it.value }
        )
    }

    private data class UiControlState(
        val session: UserSession?,
        val activeTab: AppTab,
        val webFilter: WebFilterState,
        val fileFilter: FileFilterState,
        val appraisalFilter: AppraisalFilterState,
        val taskFilter: TaskFilterState,
        val qpplSubTab: QpplSubTab,
        val qpplSearch: QpplSearchState,
        val scannedFiles: List<ScannedPendingFile>,
        val isScanning: Boolean,
        val consoleLogs: List<String>,
        val crossLinks: Pair<String?, List<com.example.data.repository.CrossModuleLink>>,
        val isSyncingGithub: Boolean,
        val lastGithubSyncMessage: String?,
        val snackbar: String?
    )

    private val uiControlFlow = combine(
        _session,
        _activeTab,
        _webFilter,
        _fileFilter,
        _appraisalFilter
    ) { session, tab, wf, ff, af ->
        listOf(session, tab, wf, ff, af)
    }.combine(
        combine(
            _taskFilter,
            _qpplSubTab,
            _qpplSearch,
            _scannedFiles,
            _isScanning
        ) { tf, qSub, qSearch, scanned, scanning ->
            listOf(tf, qSub, qSearch, scanned, scanning)
        }
    ) { a, b -> a to b }
        .combine(
            combine(_consoleLogs, _crossLinks, _isSyncingGithub, _lastGithubSyncMessage, _snackbar) { logs, cross, syncingGh, ghMsg, snack ->
                listOf(logs, cross, syncingGh, ghMsg, snack)
            }
        ) { (a, b), c ->
            @Suppress("UNCHECKED_CAST")
            UiControlState(
                session = a[0] as UserSession?,
                activeTab = a[1] as AppTab,
                webFilter = a[2] as WebFilterState,
                fileFilter = a[3] as FileFilterState,
                appraisalFilter = a[4] as AppraisalFilterState,
                taskFilter = b[0] as TaskFilterState,
                qpplSubTab = b[1] as QpplSubTab,
                qpplSearch = b[2] as QpplSearchState,
                scannedFiles = b[3] as List<ScannedPendingFile>,
                isScanning = b[4] as Boolean,
                consoleLogs = c[0] as List<String>,
                crossLinks = c[1] as Pair<String?, List<com.example.data.repository.CrossModuleLink>>,
                isSyncingGithub = c[2] as Boolean,
                lastGithubSyncMessage = c[3] as String?,
                snackbar = c[4] as String?
            )
        }

    val uiState: StateFlow<MainUiState> = combine(
        coreSnapshotFlow,
        uiControlFlow,
        selectedDocFlow
    ) { core, ui, selectedLegal ->
        MainUiState(
            session = ui.session,
            activeTab = ui.activeTab,
            webDocs = core.allDocs.filter { it.nguon == "web" },
            fileDocs = core.allDocs.filter { it.nguon == "file" },
            allDocs = core.allDocs,
            appraisals = core.appraisals,
            tasks = core.tasks,
            legalDocs = core.legalDocs,
            legalUnits = core.legalUnits,
            portalAccounts = core.accounts,
            scanFolders = core.folders,
            syncHistory = core.history,
            settingsMap = core.settings,
            webFilter = ui.webFilter,
            fileFilter = ui.fileFilter,
            appraisalFilter = ui.appraisalFilter,
            taskFilter = ui.taskFilter,
            qpplSubTab = ui.qpplSubTab,
            qpplSearch = ui.qpplSearch,
            selectedLegalDoc = selectedLegal.first,
            selectedLegalUnits = selectedLegal.second,
            selectedLegalFiles = selectedLegal.third,
            scannedFiles = ui.scannedFiles,
            isScanning = ui.isScanning,
            consoleLogs = ui.consoleLogs,
            crossLinksTargetCode = ui.crossLinks.first,
            crossLinks = ui.crossLinks.second,
            isSyncingGithub = ui.isSyncingGithub,
            lastGithubSyncMessage = ui.lastGithubSyncMessage,
            snackbarMessage = ui.snackbar
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), MainUiState())

    // =========================================================================
    // AUTHENTICATION & NAVIGATION
    // =========================================================================
    fun login(username: String, password: String): Boolean {
        val u = username.trim().lowercase()
        return when {
            u == "minhhoang" && password == "Hoang@1992" -> {
                _session.value = UserSession("minhhoang", "Lê Minh Hoàng", "full")
                _activeTab.value = AppTab.FILE_DOCS
                true
            }
            u == "admin" && password == "12345678" -> {
                _session.value = UserSession("admin", "Khách (Admin)", "guest")
                _activeTab.value = AppTab.FILE_DOCS
                true
            }
            else -> false
        }
    }

    fun logout() {
        _session.value = null
        _selectedLegalDocId.value = null
    }

    fun selectTab(tab: AppTab) {
        if (tab.fullOnly && _session.value?.isFull != true) {
            showMessage("Tài khoản Khách không có quyền truy cập mục này.")
            return
        }
        _activeTab.value = tab
    }

    fun showMessage(msg: String) {
        _snackbar.value = msg
    }

    fun consumeMessage() {
        _snackbar.value = null
    }

    fun appendConsoleLog(line: String) {
        val ts = LocalDateTime.now().format(DateTimeFormatter.ofPattern("HH:mm:ss"))
        _consoleLogs.update { (it + "[$ts] $line").takeLast(80) }
    }

    // =========================================================================
    // FILTERS
    // =========================================================================
    fun updateWebFilter(transform: (WebFilterState) -> WebFilterState) = _webFilter.update(transform)
    fun updateFileFilter(transform: (FileFilterState) -> FileFilterState) = _fileFilter.update(transform)
    fun updateAppraisalFilter(transform: (AppraisalFilterState) -> AppraisalFilterState) = _appraisalFilter.update(transform)
    fun updateTaskFilter(transform: (TaskFilterState) -> TaskFilterState) = _taskFilter.update(transform)
    fun selectQpplSubTab(sub: QpplSubTab) {
        _selectedLegalDocId.value = null
        _qpplSubTab.value = sub
    }

    // =========================================================================
    // TAB 1 & TAB 2: DOCUMENTS
    // =========================================================================
    fun saveDocument(doc: DocumentEntity) {
        viewModelScope.launch {
            repo.saveDocument(doc)
            showMessage(if (doc.id == 0L) "Đã thêm văn bản mới." else "Đã cập nhật văn bản.")
        }
    }

    fun deleteDocument(id: Long) {
        viewModelScope.launch {
            repo.deleteDocument(id)
            showMessage("Đã xóa văn bản.")
        }
    }

    fun deleteDocuments(ids: List<Long>) {
        viewModelScope.launch {
            repo.deleteDocuments(ids)
            showMessage("Đã xóa ${ids.size} văn bản đã chọn.")
        }
    }

    fun toggleDocumentDeadline(docId: Long) {
        viewModelScope.launch {
            repo.toggleDocumentDeadline(docId)
            showMessage("Đã cập nhật trạng thái Có thời hạn.")
        }
    }

    fun pushDocToTask(doc: DocumentEntity) {
        viewModelScope.launch {
            repo.createTaskFromDocument(doc)
            showMessage("Đã chuyển văn bản sang Tab 4: Theo dõi, nhắc việc.")
        }
    }

    fun pushDocToAppraisal(doc: DocumentEntity) {
        viewModelScope.launch {
            repo.createAppraisalFromDocument(doc)
            showMessage("Đã tạo hồ sơ thẩm định từ văn bản.")
        }
    }

    fun exportDocumentsCsv(docs: List<DocumentEntity>, prefix: String) {
        viewModelScope.launch {
            val file = withContext(Dispatchers.IO) { CsvExporter.exportDocumentsCsv(context, docs, prefix) }
            CsvExporter.shareFile(context, file, "text/csv")
        }
    }

    // =========================================================================
    // TAB 3: APPRAISAL
    // =========================================================================
    fun saveAppraisal(item: AppraisalEntity) {
        viewModelScope.launch {
            repo.saveAppraisal(item)
            showMessage("Đã lưu hồ sơ thẩm định.")
        }
    }

    fun addAppraisalRound(
        appraisalId: Long,
        roundNum: Int,
        action: String,
        dateStr: String,
        handler: String,
        opinion: String,
        officialCode: String = "",
        officialDate: String = "",
        officialFile: String = ""
    ) {
        viewModelScope.launch {
            repo.addAppraisalRound(appraisalId, roundNum, action, dateStr, handler, opinion, officialCode, officialDate, officialFile)
            showMessage("Đã cập nhật vòng thẩm định lần $roundNum.")
        }
    }

    fun deleteAppraisal(id: Long) {
        viewModelScope.launch {
            repo.deleteAppraisal(id)
            showMessage("Đã xóa hồ sơ thẩm định.")
        }
    }

    fun pushAppraisalToTask(item: AppraisalEntity) {
        viewModelScope.launch {
            repo.createTaskFromAppraisal(item)
            showMessage("Đã tạo nhắc việc theo dõi hồ sơ ${item.ma_ho_so}.")
        }
    }

    fun exportAppraisalsCsv(items: List<AppraisalEntity>) {
        viewModelScope.launch {
            val file = withContext(Dispatchers.IO) { CsvExporter.exportAppraisalsCsv(context, items) }
            CsvExporter.shareFile(context, file, "text/csv")
        }
    }

    // =========================================================================
    // TAB 4: TASKS
    // =========================================================================
    fun saveTask(task: TaskDirectiveEntity) {
        viewModelScope.launch {
            repo.saveTask(task)
            showMessage(if (task.id == 0L) "Đã thêm nhiệm vụ chỉ đạo mới." else "Đã cập nhật nhiệm vụ.")
        }
    }

    fun deleteTask(id: Long) {
        viewModelScope.launch {
            repo.deleteTask(id)
            showMessage("Đã xóa nhiệm vụ.")
        }
    }

    fun exportTasksCsv(tasks: List<TaskDirectiveEntity>) {
        viewModelScope.launch {
            val file = withContext(Dispatchers.IO) { CsvExporter.exportTasksCsv(context, tasks) }
            CsvExporter.shareFile(context, file, "text/csv")
        }
    }

    // =========================================================================
    // TAB 5: LEXMASTER QPPL & MINDMAP
    // =========================================================================
    fun updateQpplSearchFilter(transform: (QpplSearchState) -> QpplSearchState) = _qpplSearch.update(transform)

    fun executeLegalSearch() {
        val s = _qpplSearch.value
        if (s.keyword.isBlank()) {
            showMessage("Vui lòng nhập từ khóa tra cứu Điều/Khoản.")
            return
        }
        viewModelScope.launch {
            _qpplSearch.update { it.copy(isSearching = true, hasSearched = true) }
            val results = withContext(Dispatchers.IO) {
                repo.searchLegalProvisions(
                    keyword = s.keyword,
                    docType = s.docType.ifBlank { null },
                    issuer = s.issuer.ifBlank { null },
                    status = s.status.ifBlank { null },
                    year = s.year.ifBlank { null },
                    unitFilter = s.unitType.ifBlank { null }
                )
            }
            _qpplSearch.update { it.copy(isSearching = false, results = results) }
        }
    }

    fun openLegalDocument(docId: Long) {
        _selectedLegalDocId.value = docId
    }

    fun closeLegalDocument() {
        _selectedLegalDocId.value = null
    }

    fun saveLegalDocument(
        doc: LegalDocumentEntity,
        rawText: String,
        attachedName: String? = null,
        attachedUri: String? = null,
        attachedSize: Long = 0L
    ) {
        viewModelScope.launch {
            val id = withContext(Dispatchers.IO) {
                repo.saveLegalDocumentWithUnits(doc, rawText, attachedName, attachedUri, attachedSize)
            }
            _selectedLegalDocId.value = id
            showMessage("Đã lưu và bóc tách cấu trúc văn bản QPPL.")
        }
    }

    fun updateLegalStatus(docId: Long, status: String, notes: String?, expireDate: String?, signer: String?, effectiveDate: String?) {
        viewModelScope.launch {
            repo.updateLegalDocStatus(docId, status, notes, expireDate, signer, effectiveDate)
            showMessage("Đã cập nhật hiệu lực văn bản QPPL.")
        }
    }

    fun deleteLegalDoc(docId: Long) {
        viewModelScope.launch {
            if (_selectedLegalDocId.value == docId) _selectedLegalDocId.value = null
            repo.deleteLegalDoc(docId)
            showMessage("Đã xóa văn bản QPPL khỏi kho.")
        }
    }

    fun exportMindmapSvg(doc: LegalDocumentEntity, units: List<LegalUnitEntity>) {
        viewModelScope.launch {
            val svg = withContext(Dispatchers.IO) { MindmapSvgGenerator.generateSvg(units, doc) }
            val safeName = "Mindmap_${doc.code.replace(Regex("[^a-zA-Z0-9\\-_]"), "_").ifBlank { "QPPL" }}.svg"
            val file = withContext(Dispatchers.IO) { CsvExporter.exportSvgFile(context, safeName, svg) }
            CsvExporter.shareFile(context, file, "image/svg+xml")
        }
    }

    fun readFileMetaAndExtractText(uri: Uri, onResult: (fileName: String, fileSize: Long, extractedText: String) -> Unit) {
        viewModelScope.launch {
            val res = withContext(Dispatchers.IO) {
                var name = "van_ban"
                var size = 0L
                context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
                    val nameIdx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    val sizeIdx = cursor.getColumnIndex(OpenableColumns.SIZE)
                    if (cursor.moveToFirst()) {
                        if (nameIdx >= 0) name = cursor.getString(nameIdx) ?: name
                        if (sizeIdx >= 0) size = cursor.getLong(sizeIdx)
                    }
                }
                val ext = name.substringAfterLast('.', "").lowercase()
                val text = try {
                    context.contentResolver.openInputStream(uri)?.use { stream ->
                        when (ext) {
                            "docx" -> LegalParser.extractTextFromDocxStream(stream)
                            "txt", "md" -> stream.bufferedReader(Charsets.UTF_8).readText()
                            else -> ""
                        }
                    } ?: ""
                } catch (_: Exception) {
                    ""
                }
                Triple(name, size, text)
            }
            onResult(res.first, res.second, res.third)
        }
    }

    fun getFileDisplayName(uri: Uri): String {
        var name = uri.lastPathSegment ?: "tep_dinh_kem"
        context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (idx >= 0 && cursor.moveToFirst()) {
                name = cursor.getString(idx) ?: name
            }
        }
        return name
    }

    // =========================================================================
    // CROSS-MODULE LINKS
    // =========================================================================
    fun inspectCrossLinks(code: String, excludeModule: String = "", excludeId: Long = -1L) {
        if (code.isBlank()) {
            showMessage("Văn bản chưa có số ký hiệu để liên kết chéo.")
            return
        }
        viewModelScope.launch {
            val links = withContext(Dispatchers.IO) {
                repo.findCrossModuleLinks(code, excludeModule, excludeId)
            }
            _crossLinks.value = code to links
        }
    }

    fun dismissCrossLinks() {
        _crossLinks.value = null to emptyList()
    }

    // =========================================================================
    // TAB 6: SETTINGS, FOLDER SCAN & CLIPBOARD SYNC
    // =========================================================================
    fun addScanFolder(treeUri: Uri) {
        viewModelScope.launch {
            try {
                context.contentResolver.takePersistableUriPermission(
                    treeUri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
            } catch (_: Exception) {
            }
            val docTree = DocumentFile.fromTreeUri(context, treeUri)
            val label = docTree?.name ?: treeUri.lastPathSegment ?: "Thư mục thiết bị"
            repo.addScanFolder(treeUri.toString(), label)
            appendConsoleLog("Đã thêm thư mục quét: $label")
            showMessage("Đã lưu thư mục quét: $label")
        }
    }

    fun deleteScanFolder(id: Long) {
        viewModelScope.launch {
            repo.deleteScanFolder(id)
            showMessage("Đã xóa thư mục khỏi danh sách quét.")
        }
    }

    fun scanAllFolders() {
        val folders = uiState.value.scanFolders
        if (folders.isEmpty()) {
            showMessage("Chưa có thư mục nào được chọn để quét.")
            return
        }
        viewModelScope.launch {
            _isScanning.value = true
            appendConsoleLog("Bắt đầu quét ${folders.size} thư mục...")
            val existingPaths = uiState.value.fileDocs.map { it.file_path }.toSet()
            val found = withContext(Dispatchers.IO) {
                val list = mutableListOf<ScannedPendingFile>()
                val allowedExts = setOf("pdf", "doc", "docx", "xls", "xlsx", "txt")
                fun walk(dir: DocumentFile, depth: Int) {
                    if (depth > 3) return
                    for (child in dir.listFiles()) {
                        if (child.isDirectory) {
                            walk(child, depth + 1)
                        } else if (child.isFile) {
                            val name = child.name ?: continue
                            val ext = name.substringAfterLast('.', "").lowercase()
                            val uriStr = child.uri.toString()
                            if (ext in allowedExts && uriStr !in existingPaths) {
                                val parsed = DocParser.extractInfoFromFilename(name)
                                list.add(
                                    ScannedPendingFile(
                                        uriString = uriStr,
                                        fileName = name,
                                        soHieu = parsed.soHieu,
                                        donVi = parsed.donViBanHanh,
                                        ngayBh = parsed.ngayBanHanh,
                                        trichYeu = parsed.trichYeu,
                                        loaiVb = parsed.loaiVanBan,
                                        selected = true
                                    )
                                )
                            }
                        }
                    }
                }
                for (f in folders) {
                    val tree = DocumentFile.fromTreeUri(context, Uri.parse(f.path))
                    if (tree != null && tree.canRead()) {
                        walk(tree, 0)
                    }
                }
                list
            }
            _scannedFiles.value = found
            _isScanning.value = false
            appendConsoleLog("Quét hoàn tất: phát hiện ${found.size} tệp văn bản mới.")
            showMessage("Phát hiện ${found.size} tệp mới chưa có trong CSDL.")
        }
    }

    fun toggleScannedFileSelection(uriString: String) {
        _scannedFiles.update { list ->
            list.map { if (it.uriString == uriString) it.copy(selected = !it.selected) else it }
        }
    }

    fun importSelectedScannedFiles() {
        val selected = _scannedFiles.value.filter { it.selected }
        if (selected.isEmpty()) {
            showMessage("Chưa chọn tệp nào để nhập.")
            return
        }
        viewModelScope.launch {
            for (sf in selected) {
                repo.saveDocument(
                    DocumentEntity(
                        so_ky_hieu_vb = sf.soHieu,
                        loai_vb = sf.loaiVb,
                        phan_loai = "Văn bản Đến",
                        don_vi_gui = sf.donVi,
                        ngay_ban_hanh = sf.ngayBh,
                        ngay_nhan_vb = sf.ngayBh,
                        trich_yeu = sf.trichYeu,
                        file_path = sf.uriString,
                        nguon = "file",
                        trang_thai_xu_ly = "Chưa thực hiện"
                    )
                )
            }
            val importedUris = selected.map { it.uriString }.toSet()
            _scannedFiles.update { list -> list.filterNot { it.uriString in importedUris } }
            appendConsoleLog("Đã nhập ${selected.size} văn bản từ thư mục vào Tab 2 (Quản lý VB).")
            showMessage("Đã nhập thành công ${selected.size} văn bản vào Tab 2.")
        }
    }

    fun saveAccount(account: PortalAccountEntity) {
        viewModelScope.launch {
            repo.saveAccount(account)
            appendConsoleLog("Đã lưu tài khoản VBDH: ${account.username}")
            showMessage("Đã lưu tài khoản ${account.username}.")
        }
    }

    fun deleteAccount(id: Long) {
        viewModelScope.launch {
            repo.deleteAccount(id)
            showMessage("Đã xóa tài khoản VBDH.")
        }
    }

    fun saveSetting(key: String, value: String) {
        viewModelScope.launch {
            repo.saveSetting(key, value)
        }
    }

    fun importVbdhClipboard(rawText: String, accountUsername: String) {
        viewModelScope.launch {
            val count = withContext(Dispatchers.IO) {
                repo.importVbdhClipboard(rawText, accountUsername)
            }
            if (count > 0) {
                appendConsoleLog("Nhập Clipboard VBDH ($accountUsername): +$count văn bản mới.")
                showMessage("Đã nhập $count văn bản VBDH từ Clipboard!")
            } else {
                appendConsoleLog("Không nhận diện được dòng bảng VBDH hợp lệ trong Clipboard.")
                showMessage("Dữ liệu dán chưa đúng định dạng bảng Tab (TT | Số đến | Số ký hiệu | Đơn vị | Trích yếu).")
            }
        }
    }

    fun recordManualSyncAttempt(account: String) {
        viewModelScope.launch {
            repo.addSyncLog(
                account = account,
                status = "Ghi nhận",
                newCount = 0,
                msg = "Phiên đồng bộ thủ công trên Android — dùng 'Dán bảng VBDH' để nạp danh sách từ cổng VBDH."
            )
            appendConsoleLog("Đã ghi nhật ký phiên kiểm tra đồng bộ cho $account.")
        }
    }

    fun syncFromGitHubDb(
        customUrl: String? = null,
        githubToken: String? = null,
        silent: Boolean = false
    ) {
        if (_isSyncingGithub.value) return
        viewModelScope.launch {
            _isSyncingGithub.value = true
            val urlToUse = customUrl?.takeIf { it.isNotBlank() }
                ?: uiState.value.settingsMap["github_db_url"]
                ?: GitHubDatabaseSync.DEFAULT_GITHUB_DB_URL

            if (!customUrl.isNullOrBlank()) {
                repo.saveSetting("github_db_url", customUrl.trim())
            }

            val resultMsg = withContext(Dispatchers.IO) {
                when (val dl = GitHubDatabaseSync.downloadDatabaseFromGitHub(context, urlToUse, githubToken)) {
                    is GitHubDownloadResult.Error -> {
                        "Chưa tải được database.db: ${dl.message}"
                    }
                    is GitHubDownloadResult.Success -> {
                        try {
                            val snap = GitHubDatabaseSync.parseSqliteFile(dl.file)
                            val count = repo.importSqliteSnapshot(snap, "GitHub (${dl.resolvedUrl.substringAfterLast('/')})")
                            if (count > 0) {
                                "Đã đồng bộ từ GitHub: ${snap.documents.size} VB, ${snap.appraisals.size} Thẩm định, ${snap.tasks.size} Nhắc việc, ${snap.legalDocs.size} QPPL."
                            } else {
                                "Tệp database.db tải về chưa có dữ liệu bảng hợp lệ."
                            }
                        } catch (e: Exception) {
                            "Lỗi đọc database.db: ${e.message ?: "Không xác định"}"
                        }
                    }
                }
            }

            _lastGithubSyncMessage.value = resultMsg
            _isSyncingGithub.value = false
            appendConsoleLog(resultMsg)
            if (!silent) {
                showMessage(resultMsg)
            }
        }
    }

    fun importLocalDbUri(uri: Uri) {
        if (_isSyncingGithub.value) return
        viewModelScope.launch {
            _isSyncingGithub.value = true
            val msg = withContext(Dispatchers.IO) {
                val file = GitHubDatabaseSync.copyUriToTempDb(context, uri)
                    ?: return@withContext "Tệp được chọn không phải định dạng SQLite (.db) hợp lệ."
                try {
                    val snap = GitHubDatabaseSync.parseSqliteFile(file)
                    val count = repo.importSqliteSnapshot(snap, "Tệp database.db trên máy")
                    if (count > 0) {
                        "Đã nạp từ tệp .db: ${snap.documents.size} VB, ${snap.appraisals.size} Thẩm định, ${snap.tasks.size} Nhắc việc, ${snap.legalDocs.size} QPPL."
                    } else {
                        "Tệp .db không có bảng dữ liệu tương thích."
                    }
                } catch (e: Exception) {
                    "Lỗi đọc tệp .db: ${e.message ?: "Không xác định"}"
                }
            }
            _lastGithubSyncMessage.value = msg
            _isSyncingGithub.value = false
            showMessage(msg)
        }
    }
}
