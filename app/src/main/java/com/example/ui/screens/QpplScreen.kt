package com.example.ui.screens

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.FileOpen
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.ScrollableTabRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.R
import com.example.data.local.LegalDocumentEntity
import com.example.domain.parser.LegalParser
import com.example.domain.parser.VietnameseUtils
import com.example.ui.MainUiState
import com.example.ui.MainViewModel
import com.example.ui.QpplSubTab
import com.example.ui.components.CompactActionPill
import com.example.ui.components.CompactPillChip
import com.example.ui.components.CompactSearchField
import com.example.ui.components.SemanticBadge
import com.example.ui.components.StatSummaryCard
import com.example.ui.components.StatusBadge
import com.example.ui.theme.SemanticColors

@Composable
fun QpplScreen(
    uiState: MainUiState,
    viewModel: MainViewModel
) {
    if (uiState.selectedLegalDoc != null) {
        QpplDetailScreen(
            doc = uiState.selectedLegalDoc,
            units = uiState.selectedLegalUnits,
            files = uiState.selectedLegalFiles,
            onBack = { viewModel.closeLegalDocument() },
            onExportSvg = { viewModel.exportMindmapSvg(uiState.selectedLegalDoc, uiState.selectedLegalUnits) },
            onInspectLinks = { viewModel.inspectCrossLinks(uiState.selectedLegalDoc.code, "qppl", uiState.selectedLegalDoc.id) }
        )
        return
    }

    val subTabs = QpplSubTab.entries
    Column(
        modifier = Modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        ScrollableTabRow(
            selectedTabIndex = subTabs.indexOf(uiState.qpplSubTab),
            edgePadding = 8.dp
        ) {
            subTabs.forEach { st ->
                Tab(
                    selected = uiState.qpplSubTab == st,
                    onClick = { viewModel.selectQpplSubTab(st) },
                    modifier = Modifier.height(36.dp).testTag("qppl_subtab_${st.name.lowercase()}"),
                    text = { Text(st.label, maxLines = 1, style = MaterialTheme.typography.labelMedium) }
                )
            }
        }

        Box(
            modifier = Modifier
                .widthIn(max = 980.dp)
                .fillMaxSize()
                .padding(horizontal = 10.dp)
        ) {
            when (uiState.qpplSubTab) {
                QpplSubTab.DASHBOARD -> QpplDashboardPane(uiState, viewModel)
                QpplSubTab.SEARCH -> QpplSearchPane(uiState, viewModel)
                QpplSubTab.DOCUMENTS -> QpplDocumentsPane(uiState, viewModel)
                QpplSubTab.TRACKING -> QpplTrackingPane(uiState, viewModel)
                QpplSubTab.UPLOAD -> QpplUploadPane(viewModel)
            }
        }
    }
}

@Composable
private fun QpplDashboardPane(uiState: MainUiState, viewModel: MainViewModel) {
    val docs = uiState.legalDocs
    val validCount = docs.count { it.status == "Còn hiệu lực" }
    val expiredOrAmended = docs.size - validCount
    val unitsCount = uiState.legalUnits.size
    var quickQuery by remember { mutableStateOf("") }

    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        item {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                StatSummaryCard("VB QPPL", docs.size.toString(), MaterialTheme.colorScheme.primary, Modifier.weight(1f)) {
                    viewModel.selectQpplSubTab(QpplSubTab.DOCUMENTS)
                }
                StatSummaryCard("Hiệu lực", validCount.toString(), SemanticColors.SuccessFg, Modifier.weight(1f)) {
                    viewModel.selectQpplSubTab(QpplSubTab.TRACKING)
                }
                StatSummaryCard("Hết/Sửa", expiredOrAmended.toString(), SemanticColors.WarningFg, Modifier.weight(1f)) {
                    viewModel.selectQpplSubTab(QpplSubTab.TRACKING)
                }
                StatSummaryCard("Điều/Khoản", unitsCount.toString(), MaterialTheme.colorScheme.secondary, Modifier.weight(1f)) {
                    viewModel.selectQpplSubTab(QpplSubTab.SEARCH)
                }
            }
        }

        item {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                CompactSearchField(
                    value = quickQuery,
                    onValueChange = { quickQuery = it },
                    placeholder = "Tra cứu nhanh Điều/Khoản (VD: thể thức, ban hành)...",
                    onSearchAction = {
                        viewModel.updateQpplSearchFilter { it.copy(keyword = quickQuery) }
                        viewModel.selectQpplSubTab(QpplSubTab.SEARCH)
                        if (quickQuery.isNotBlank()) viewModel.executeLegalSearch()
                    },
                    modifier = Modifier.weight(1f).testTag("qppl_quick_search_input")
                )
                Surface(
                    shape = RoundedCornerShape(9.dp),
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier
                        .height(38.dp)
                        .clickable {
                            viewModel.updateQpplSearchFilter { it.copy(keyword = quickQuery) }
                            viewModel.selectQpplSubTab(QpplSubTab.SEARCH)
                            if (quickQuery.isNotBlank()) viewModel.executeLegalSearch()
                        }
                        .testTag("qppl_quick_search_button")
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(Icons.Default.Search, contentDescription = "Tìm", tint = androidx.compose.ui.graphics.Color.White, modifier = Modifier.size(15.dp))
                        Text("Tìm", style = MaterialTheme.typography.labelSmall, color = androidx.compose.ui.graphics.Color.White, fontWeight = FontWeight.Bold)
                    }
                }
            }
        }

        items(docs, key = { it.id }) { doc ->
            LegalDocSummaryCard(
                doc = doc,
                onClick = { viewModel.openLegalDocument(doc.id) },
                onDelete = null
            )
        }
    }
}

@Composable
private fun QpplSearchPane(uiState: MainUiState, viewModel: MainViewModel) {
    val search = uiState.qpplSearch
    Column(modifier = Modifier.fillMaxSize().padding(top = 6.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            CompactSearchField(
                value = search.keyword,
                onValueChange = { kw -> viewModel.updateQpplSearchFilter { it.copy(keyword = kw) } },
                placeholder = "Từ khóa Điều/Khoản (hỗ trợ không dấu)...",
                onSearchAction = { viewModel.executeLegalSearch() },
                modifier = Modifier.weight(1f).testTag("qppl_search_input")
            )
            Surface(
                shape = RoundedCornerShape(9.dp),
                color = MaterialTheme.colorScheme.primary,
                modifier = Modifier
                    .height(38.dp)
                    .clickable { viewModel.executeLegalSearch() }
                    .testTag("qppl_search_button")
            ) {
                Box(modifier = Modifier.padding(horizontal = 12.dp), contentAlignment = Alignment.Center) {
                    Text("Tra cứu", style = MaterialTheme.typography.labelSmall, color = androidx.compose.ui.graphics.Color.White, fontWeight = FontWeight.Bold)
                }
            }
        }

        Spacer(Modifier.height(5.dp))
        Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(5.dp)
        ) {
            listOf("" to "Tất cả", "article" to "Điều", "clause" to "Khoản", "point" to "Điểm").forEach { (k, label) ->
                CompactPillChip(
                    label = label,
                    selected = search.unitType == k,
                    onClick = {
                        viewModel.updateQpplSearchFilter { it.copy(unitType = k) }
                        if (search.keyword.isNotBlank()) viewModel.executeLegalSearch()
                    }
                )
            }
            listOf("" to "Mọi hiệu lực", "Còn hiệu lực" to "Còn hiệu lực", "Hết hiệu lực" to "Hết hiệu lực").forEach { (st, label) ->
                CompactPillChip(
                    label = label,
                    selected = search.status == st,
                    onClick = {
                        viewModel.updateQpplSearchFilter { it.copy(status = st) }
                        if (search.keyword.isNotBlank()) viewModel.executeLegalSearch()
                    },
                    accentColor = MaterialTheme.colorScheme.secondary
                )
            }
        }

        Spacer(Modifier.height(6.dp))

        when {
            search.isSearching -> {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }
            }
            !search.hasSearched -> {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Text(
                        "Nhập từ khóa và nhấn Tra cứu để tìm kiếm sâu đến từng Điều, Khoản, Điểm.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
            search.results.isEmpty() -> {
                Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Text("Không tìm thấy Điều/Khoản nào khớp '${search.keyword}'.")
                }
            }
            else -> {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(bottom = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(search.results, key = { it.doc.id }) { res ->
                        Card(
                            shape = RoundedCornerShape(10.dp),
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.45f)),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                                Row(
                                    modifier = Modifier.fillMaxWidth().clickable { viewModel.openLegalDocument(res.doc.id) },
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(
                                            text = "${res.doc.doc_type} ${res.doc.code}",
                                            style = MaterialTheme.typography.labelLarge,
                                            color = MaterialTheme.colorScheme.primary,
                                            fontWeight = FontWeight.Bold
                                        )
                                        Text(
                                            text = res.doc.title,
                                            style = MaterialTheme.typography.bodySmall,
                                            maxLines = 2,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                    Spacer(Modifier.width(6.dp))
                                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                        SemanticBadge("${res.termOccurrences} khớp", SemanticColors.InfoBg, SemanticColors.InfoFg)
                                        SemanticBadge("${res.matchCount} đoạn", SemanticColors.SuccessBg, SemanticColors.SuccessFg)
                                    }
                                }
                                HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                                res.provisions.take(5).forEach { p ->
                                    Surface(
                                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f),
                                        shape = RoundedCornerShape(7.dp),
                                        modifier = Modifier.fillMaxWidth().clickable { viewModel.openLegalDocument(res.doc.id) }
                                    ) {
                                        Column(modifier = Modifier.padding(8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                            Text(
                                                text = p.fullPath.ifBlank { "${p.articleDesc} • ${p.clauseDesc}" },
                                                style = MaterialTheme.typography.labelSmall,
                                                color = MaterialTheme.colorScheme.secondary,
                                                fontWeight = FontWeight.Bold
                                            )
                                            HighlightedSnippet(snippet = p.snippet, keyword = search.keyword)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun HighlightedSnippet(snippet: String, keyword: String) {
    val highlightBg = SemanticColors.WarningBg
    val highlightFg = SemanticColors.WarningFg
    val annotated = remember(snippet, keyword) {
        buildAnnotatedString {
            if (keyword.isBlank()) {
                append(snippet)
            } else {
                var idx = 0
                val lowerSnippet = snippet.lowercase()
                val lowerKw = keyword.trim().lowercase()
                while (idx < snippet.length) {
                    val found = lowerSnippet.indexOf(lowerKw, idx)
                    if (found < 0) {
                        append(snippet.substring(idx))
                        break
                    }
                    if (found > idx) append(snippet.substring(idx, found))
                    withStyle(SpanStyle(background = highlightBg, color = highlightFg, fontWeight = FontWeight.Bold)) {
                        append(snippet.substring(found, found + lowerKw.length))
                    }
                    idx = found + lowerKw.length
                }
            }
        }
    }
    Text(text = annotated, style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.5.sp))
}

@Composable
private fun QpplDocumentsPane(uiState: MainUiState, viewModel: MainViewModel) {
    var kw by remember { mutableStateOf("") }
    var selectedType by remember { mutableStateOf("Tất cả") }
    val filtered = remember(uiState.legalDocs, kw, selectedType) {
        uiState.legalDocs.filter { d ->
            val mKw = kw.isBlank() ||
                d.code.contains(kw, ignoreCase = true) ||
                d.title.contains(kw, ignoreCase = true) ||
                d.issuer.contains(kw, ignoreCase = true)
            val mType = selectedType == "Tất cả" || d.doc_type == selectedType
            mKw && mType
        }
    }

    Column(modifier = Modifier.fillMaxSize().padding(top = 6.dp)) {
        CompactSearchField(
            value = kw,
            onValueChange = { kw = it },
            placeholder = "Lọc theo số hiệu, tên văn bản, cơ quan...",
            modifier = Modifier.fillMaxWidth()
        )
        Spacer(Modifier.height(5.dp))
        Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(5.dp)
        ) {
            (listOf("Tất cả") + VietnameseUtils.DOC_TYPES).forEach { dt ->
                CompactPillChip(selected = selectedType == dt, onClick = { selectedType = dt }, label = dt)
            }
        }
        Spacer(Modifier.height(6.dp))
        if (filtered.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text(stringResource(R.string.empty_qppl))
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                items(filtered, key = { it.id }) { doc ->
                    LegalDocSummaryCard(
                        doc = doc,
                        onClick = { viewModel.openLegalDocument(doc.id) },
                        onDelete = { viewModel.deleteLegalDoc(doc.id) }
                    )
                }
            }
        }
    }
}

@Composable
private fun QpplTrackingPane(uiState: MainUiState, viewModel: MainViewModel) {
    var editingDoc by remember { mutableStateOf<LegalDocumentEntity?>(null) }

    if (editingDoc != null) {
        val doc = editingDoc!!
        var status by remember { mutableStateOf(doc.status) }
        var effectiveDate by remember { mutableStateOf(doc.effective_date) }
        var expireDate by remember { mutableStateOf(doc.expire_date) }
        var signer by remember { mutableStateOf(doc.signer) }
        var notes by remember { mutableStateOf(doc.notes) }

        AlertDialog(
            onDismissRequest = { editingDoc = null },
            title = { Text("Hiệu lực: ${doc.code}") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("Còn hiệu lực", "Hết hiệu lực", "Đã sửa đổi, bổ sung", "Chưa có hiệu lực").forEach { st ->
                            FilterChip(selected = status == st, onClick = { status = st }, label = { Text(st) })
                        }
                    }
                    OutlinedTextField(value = effectiveDate, onValueChange = { effectiveDate = it }, label = { Text("Ngày hiệu lực") }, singleLine = true)
                    OutlinedTextField(value = expireDate, onValueChange = { expireDate = it }, label = { Text("Ngày hết hiệu lực") }, singleLine = true)
                    OutlinedTextField(value = signer, onValueChange = { signer = it }, label = { Text("Người ký") }, singleLine = true)
                    OutlinedTextField(value = notes, onValueChange = { notes = it }, label = { Text("Ghi chú / Thay thế bởi") }, minLines = 2)
                }
            },
            confirmButton = {
                Button(onClick = {
                    viewModel.updateLegalStatus(doc.id, status, notes, expireDate, signer, effectiveDate)
                    editingDoc = null
                }) { Text("Lưu") }
            },
            dismissButton = { TextButton(onClick = { editingDoc = null }) { Text("Hủy") } }
        )
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(top = 6.dp),
        contentPadding = PaddingValues(bottom = 16.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        items(uiState.legalDocs, key = { it.id }) { doc ->
            Card(
                shape = RoundedCornerShape(10.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f)),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(doc.code, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
                        StatusBadge(doc.status)
                    }
                    Text(doc.title, style = MaterialTheme.typography.bodyMedium.copy(fontSize = 13.sp), maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Text(
                        text = "Hiệu lực: ${doc.effective_date.ifBlank { "—" }} • Hết hạn: ${doc.expire_date.ifBlank { "Không xác định" }}",
                        style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    if (doc.notes.isNotBlank()) {
                        Text("Ghi chú: ${doc.notes}", style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp), color = MaterialTheme.colorScheme.secondary)
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        CompactActionPill("Cập nhật hiệu lực", Icons.Default.Edit, MaterialTheme.colorScheme.primary, onClick = { editingDoc = doc })
                        CompactActionPill("Đọc văn bản", null, MaterialTheme.colorScheme.secondary, onClick = { viewModel.openLegalDocument(doc.id) })
                    }
                }
            }
        }
    }
}

@Composable
private fun QpplUploadPane(viewModel: MainViewModel) {
    var code by remember { mutableStateOf("") }
    var docType by remember { mutableStateOf("Thông tư") }
    var title by remember { mutableStateOf("") }
    var issuer by remember { mutableStateOf("") }
    var signer by remember { mutableStateOf("") }
    var issueDate by remember { mutableStateOf("") }
    var effectiveDate by remember { mutableStateOf("") }
    var domain by remember { mutableStateOf("") }
    var rawText by remember { mutableStateOf("") }
    var attachedName by remember { mutableStateOf<String?>(null) }
    var attachedUri by remember { mutableStateOf<String?>(null) }
    var attachedSize by remember { mutableStateOf(0L) }
    var previewUnitCount by remember { mutableStateOf(0) }

    val filePicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            viewModel.readFileMetaAndExtractText(uri) { name, size, text ->
                attachedName = name
                attachedUri = uri.toString()
                attachedSize = size
                if (text.isNotBlank()) {
                    rawText = text
                    val meta = LegalParser.detectMetadata(text)
                    if (meta.code.isNotBlank()) code = meta.code
                    if (meta.docType.isNotBlank()) docType = meta.docType
                    if (meta.title.isNotBlank()) title = meta.title
                    if (meta.issuer.isNotBlank()) issuer = meta.issuer
                    if (meta.signer.isNotBlank()) signer = meta.signer
                    if (meta.issueDate.isNotBlank()) issueDate = meta.issueDate
                    if (meta.effectiveDate.isNotBlank()) effectiveDate = meta.effectiveDate
                    previewUnitCount = LegalParser.parseLegalText(text).size
                    viewModel.showMessage("Đã trích xuất $name và bóc tách $previewUnitCount đơn vị cấu trúc!")
                } else {
                    viewModel.showMessage("Đã đính kèm $name. Hãy dán nội dung văn bản để bóc tách Điều/Khoản.")
                }
            }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        OutlinedButton(
            onClick = { filePicker.launch(arrayOf("*/*")) },
            modifier = Modifier.fillMaxWidth().testTag("qppl_pick_docx_button")
        ) {
            Icon(Icons.Default.FileOpen, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(6.dp))
            Text(attachedName?.let { "Đã chọn: $it" } ?: "Chọn tệp Word (.docx) hoặc .txt để bóc tách")
        }

        OutlinedTextField(
            value = rawText,
            onValueChange = { rawText = it },
            label = { Text("Nội dung toàn văn QPPL (dán hoặc trích xuất từ .docx)") },
            minLines = 4,
            maxLines = 8,
            modifier = Modifier.fillMaxWidth().testTag("qppl_upload_raw_text")
        )

        OutlinedButton(
            onClick = {
                if (rawText.isBlank()) {
                    viewModel.showMessage("Vui lòng nhập hoặc nạp nội dung trước khi phân tích.")
                    return@OutlinedButton
                }
                val meta = LegalParser.detectMetadata(rawText)
                if (meta.code.isNotBlank()) code = meta.code
                if (meta.docType.isNotBlank()) docType = meta.docType
                if (meta.title.isNotBlank()) title = meta.title
                if (meta.issuer.isNotBlank()) issuer = meta.issuer
                if (meta.signer.isNotBlank()) signer = meta.signer
                if (meta.issueDate.isNotBlank()) issueDate = meta.issueDate
                if (meta.effectiveDate.isNotBlank()) effectiveDate = meta.effectiveDate
                previewUnitCount = LegalParser.parseLegalText(rawText).size
                viewModel.showMessage("Phân tích tự động thành công: $previewUnitCount Điều/Khoản/Chương!")
            },
            modifier = Modifier.fillMaxWidth().testTag("qppl_auto_parse_button")
        ) {
            Icon(Icons.Default.AutoAwesome, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(6.dp))
            Text("Phân tích & Bóc tách cấu trúc tự động")
        }

        if (previewUnitCount > 0) {
            SemanticBadge("Đã bóc tách $previewUnitCount đơn vị cấu trúc", SemanticColors.SuccessBg, SemanticColors.SuccessFg)
        }

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(value = code, onValueChange = { code = it }, label = { Text("Số ký hiệu *") }, singleLine = true, modifier = Modifier.weight(1f))
            OutlinedTextField(value = docType, onValueChange = { docType = it }, label = { Text("Loại văn bản") }, singleLine = true, modifier = Modifier.weight(1f))
        }
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tên gọi / Trích yếu *") },
            minLines = 2,
            modifier = Modifier.fillMaxWidth().testTag("qppl_upload_title")
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(value = issuer, onValueChange = { issuer = it }, label = { Text("Cơ quan ban hành") }, singleLine = true, modifier = Modifier.weight(1f))
            OutlinedTextField(value = signer, onValueChange = { signer = it }, label = { Text("Người ký") }, singleLine = true, modifier = Modifier.weight(1f))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(value = issueDate, onValueChange = { issueDate = it }, label = { Text("Ngày ban hành") }, singleLine = true, modifier = Modifier.weight(1f))
            OutlinedTextField(value = effectiveDate, onValueChange = { effectiveDate = it }, label = { Text("Ngày hiệu lực") }, singleLine = true, modifier = Modifier.weight(1f))
        }
        OutlinedTextField(value = domain, onValueChange = { domain = it }, label = { Text("Lĩnh vực") }, singleLine = true, modifier = Modifier.fillMaxWidth())

        Button(
            onClick = {
                if (title.isBlank()) {
                    viewModel.showMessage("Vui lòng nhập tên văn bản QPPL.")
                    return@Button
                }
                viewModel.saveLegalDocument(
                    doc = LegalDocumentEntity(
                        code = code.trim(),
                        title = title.trim(),
                        doc_type = docType.trim().ifBlank { "Văn bản" },
                        issuer = issuer.trim(),
                        signer = signer.trim(),
                        issue_date = issueDate.trim(),
                        effective_date = effectiveDate.trim(),
                        status = "Còn hiệu lực",
                        domain = domain.trim()
                    ),
                    rawText = rawText,
                    attachedName = attachedName,
                    attachedUri = attachedUri,
                    attachedSize = attachedSize
                )
            },
            modifier = Modifier.fillMaxWidth().height(48.dp).testTag("qppl_upload_save_button")
        ) {
            Text("Lưu vào Kho văn bản QPPL & Mở sơ đồ Mindmap")
        }
    }
}

@Composable
private fun LegalDocSummaryCard(
    doc: LegalDocumentEntity,
    onClick: () -> Unit,
    onDelete: (() -> Unit)?
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .testTag("qppl_doc_card_${doc.id}"),
        shape = RoundedCornerShape(10.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
    ) {
        Column(modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalAlignment = Alignment.CenterVertically) {
                    SemanticBadge(doc.doc_type, SemanticColors.InfoBg, SemanticColors.InfoFg)
                    Text(
                        text = doc.code.ifBlank { "QPPL" },
                        style = MaterialTheme.typography.labelLarge.copy(fontSize = 12.5.sp),
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold
                    )
                }
                StatusBadge(doc.status)
            }
            Text(
                text = doc.title,
                style = MaterialTheme.typography.bodyMedium.copy(fontSize = 13.sp, lineHeight = 17.sp),
                fontWeight = FontWeight.Medium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = buildString {
                        append(doc.issuer.ifBlank { "Cơ quan TW" })
                        if (doc.issue_date.isNotBlank()) append(" • BH: ${doc.issue_date}")
                        if (doc.effective_date.isNotBlank()) append(" • HL: ${doc.effective_date}")
                        if (doc.domain.isNotBlank()) append(" • ${doc.domain}")
                    },
                    style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.weight(1f),
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                if (onDelete != null) {
                    CompactActionPill("Xóa", Icons.Default.Delete, MaterialTheme.colorScheme.error, onClick = onDelete)
                }
            }
        }
    }
}
