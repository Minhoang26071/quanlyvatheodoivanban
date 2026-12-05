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
import androidx.compose.foundation.layout.heightIn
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
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AttachFile
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material.icons.filled.SelectAll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.R
import com.example.data.local.DocumentEntity
import com.example.domain.parser.DocParser
import com.example.ui.MainUiState
import com.example.ui.MainViewModel
import com.example.ui.components.CompactActionPill
import com.example.ui.components.CompactPillChip
import com.example.ui.components.CompactSearchField
import com.example.ui.components.DocumentDetailDialog
import com.example.ui.components.DocumentPickerDialog
import com.example.ui.components.SecurityBadge
import com.example.ui.components.SemanticBadge
import com.example.ui.components.StandardUnitPickerDialog
import com.example.ui.components.StatusBadge
import com.example.ui.theme.SemanticColors

@Composable
fun FileDocsScreen(
    uiState: MainUiState,
    viewModel: MainViewModel
) {
    val filter = uiState.fileFilter
    val docs = uiState.fileDocs
    val isFull = uiState.session?.isFull == true

    var editingDoc by remember { mutableStateOf<DocumentEntity?>(null) }
    var inspectingDoc by remember { mutableStateOf<DocumentEntity?>(null) }
    var selectionMode by remember { mutableStateOf(false) }
    var selectedIds by remember { mutableStateOf(setOf<Long>()) }

    val filtered = remember(docs, filter) {
        docs.filter { d ->
            val matchKw = filter.keyword.isBlank() ||
                d.trich_yeu.contains(filter.keyword, ignoreCase = true) ||
                d.so_ky_hieu_vb.contains(filter.keyword, ignoreCase = true) ||
                d.don_vi_gui.contains(filter.keyword, ignoreCase = true) ||
                d.don_vi_thuc_hien.contains(filter.keyword, ignoreCase = true)
            val matchPhanLoai = filter.phanLoai == "Tất cả" || d.phan_loai == filter.phanLoai
            val matchLoaiVb = filter.loaiVb == "Tất cả" || d.loai_vb == filter.loaiVb
            val matchStatus = filter.trangThai == "Tất cả" || d.trang_thai_xu_ly == filter.trangThai
            val matchCoHan = !filter.onlyCoHan || d.co_thoi_han == 1
            matchKw && matchPhanLoai && matchLoaiVb && matchStatus && matchCoHan
        }
    }

    if (inspectingDoc != null) {
        val d = inspectingDoc!!
        DocumentDetailDialog(
            doc = d,
            onDismiss = { inspectingDoc = null },
            onInspectLinks = { viewModel.inspectCrossLinks(d.so_ky_hieu_vb, "file", d.id) },
            onPushToTask = { viewModel.pushDocToTask(d) },
            onPushToAppraisal = if (isFull) ({ viewModel.pushDocToAppraisal(d) }) else null,
            onMessage = { viewModel.showMessage(it) }
        )
    }

    if (editingDoc != null) {
        FileDocumentEditorDialog(
            initial = editingDoc!!,
            allDocs = uiState.allDocs,
            viewModel = viewModel,
            onSave = { doc ->
                viewModel.saveDocument(doc)
                editingDoc = null
            },
            onDismiss = { editingDoc = null }
        )
    }

    Scaffold(
        floatingActionButton = {
            FloatingActionButton(
                onClick = { editingDoc = DocumentEntity(nguon = "file") },
                modifier = Modifier.size(48.dp).testTag("add_file_doc_fab")
            ) {
                Icon(Icons.Default.Add, contentDescription = "Thêm văn bản mới")
            }
        }
    ) { inner ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(inner)
                .padding(horizontal = 10.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Column(modifier = Modifier.widthIn(max = 980.dp).fillMaxSize()) {
                Spacer(Modifier.height(6.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    CompactSearchField(
                        value = filter.keyword,
                        onValueChange = { kw -> viewModel.updateFileFilter { it.copy(keyword = kw) } },
                        placeholder = "Tìm SKH, trích yếu, đơn vị...",
                        modifier = Modifier.weight(1f).testTag("file_search_input")
                    )
                    Surface(
                        shape = RoundedCornerShape(9.dp),
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        modifier = Modifier
                            .height(38.dp)
                            .clickable { viewModel.exportDocumentsCsv(filtered, "Quan_Ly_Van_Ban") }
                            .testTag("file_export_csv_button")
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 9.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(3.dp)
                        ) {
                            Icon(Icons.Default.Download, contentDescription = "Xuất CSV", modifier = Modifier.size(15.dp))
                            Text("${filtered.size}", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                        }
                    }
                    Surface(
                        shape = RoundedCornerShape(9.dp),
                        color = if (selectionMode) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                        modifier = Modifier
                            .size(38.dp)
                            .clickable {
                                selectionMode = !selectionMode
                                if (!selectionMode) selectedIds = emptySet()
                            }
                            .testTag("file_toggle_select_mode")
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Icon(Icons.Default.SelectAll, contentDescription = "Chọn nhiều", modifier = Modifier.size(18.dp))
                        }
                    }
                }

                if (selectionMode && selectedIds.isNotEmpty()) {
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            "Đã chọn ${selectedIds.size} văn bản",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary
                        )
                        CompactActionPill(
                            label = "Xóa ${selectedIds.size} mục",
                            icon = Icons.Default.Delete,
                            tint = MaterialTheme.colorScheme.error,
                            onClick = {
                                viewModel.deleteDocuments(selectedIds.toList())
                                selectedIds = emptySet()
                                selectionMode = false
                            },
                            modifier = Modifier.testTag("file_batch_delete_button")
                        )
                    }
                }

                Spacer(Modifier.height(5.dp))
                Row(
                    modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    listOf("Tất cả", "Văn bản Đến", "Văn bản Đi", "Chưa phân loại").forEach { pl ->
                        CompactPillChip(
                            label = pl,
                            selected = filter.phanLoai == pl,
                            onClick = { viewModel.updateFileFilter { it.copy(phanLoai = pl) } }
                        )
                    }
                    CompactPillChip(
                        label = "Có hạn (${docs.count { it.co_thoi_han == 1 }})",
                        selected = filter.onlyCoHan,
                        onClick = { viewModel.updateFileFilter { it.copy(onlyCoHan = !it.onlyCoHan) } },
                        accentColor = SemanticColors.WarningFg
                    )

                    var typeMenu by remember { mutableStateOf(false) }
                    Box {
                        CompactPillChip(
                            label = "Loại: ${filter.loaiVb}",
                            selected = filter.loaiVb != "Tất cả",
                            onClick = { typeMenu = true },
                            accentColor = MaterialTheme.colorScheme.secondary
                        )
                        DropdownMenu(expanded = typeMenu, onDismissRequest = { typeMenu = false }) {
                            DropdownMenuItem(
                                text = { Text("Tất cả") },
                                onClick = {
                                    viewModel.updateFileFilter { it.copy(loaiVb = "Tất cả") }
                                    typeMenu = false
                                }
                            )
                            DocParser.DANH_SACH_LOAI_VB.forEach { t ->
                                DropdownMenuItem(
                                    text = { Text(t) },
                                    onClick = {
                                        viewModel.updateFileFilter { it.copy(loaiVb = t) }
                                        typeMenu = false
                                    }
                                )
                            }
                        }
                    }
                }

                Spacer(Modifier.height(6.dp))

                if (filtered.isEmpty()) {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Text(
                            text = stringResource(R.string.empty_documents),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                } else {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(bottom = 72.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        items(filtered, key = { it.id }) { doc ->
                            val isChecked = doc.id in selectedIds
                            Card(
                                shape = RoundedCornerShape(10.dp),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                                border = BorderStroke(
                                    1.dp,
                                    if (isChecked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline.copy(alpha = 0.4f)
                                ),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable {
                                        if (selectionMode) {
                                            selectedIds = if (isChecked) selectedIds - doc.id else selectedIds + doc.id
                                        } else {
                                            inspectingDoc = doc
                                        }
                                    }
                                    .testTag("file_doc_card_${doc.id}")
                            ) {
                                Column(
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.SpaceBetween
                                    ) {
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(5.dp),
                                            modifier = Modifier.weight(1f)
                                        ) {
                                            if (selectionMode) {
                                                Checkbox(
                                                    checked = isChecked,
                                                    onCheckedChange = { c ->
                                                        selectedIds = if (c) selectedIds + doc.id else selectedIds - doc.id
                                                    },
                                                    modifier = Modifier.size(20.dp)
                                                )
                                            }
                                            SemanticBadge(
                                                if (doc.phan_loai == "Văn bản Đi") "Đi" else if (doc.phan_loai == "Văn bản Đến") "Đến" else "Khác",
                                                if (doc.phan_loai == "Văn bản Đi") SemanticColors.InfoBg else SemanticColors.PurpleBg,
                                                if (doc.phan_loai == "Văn bản Đi") SemanticColors.InfoFg else SemanticColors.PurpleFg
                                            )
                                            Text(
                                                text = doc.so_ky_hieu_vb.ifBlank { "Chưa có SKH" },
                                                style = MaterialTheme.typography.labelLarge.copy(fontSize = 12.5.sp),
                                                color = MaterialTheme.colorScheme.primary,
                                                fontWeight = FontWeight.Bold,
                                                maxLines = 1,
                                                overflow = TextOverflow.Ellipsis
                                            )
                                            Text(
                                                text = "• ${doc.loai_vb}",
                                                style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.5.sp),
                                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                                maxLines = 1
                                            )
                                        }
                                        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                            if (doc.do_mat != "Không mật" && doc.do_mat.isNotBlank()) {
                                                SecurityBadge(doc.do_mat)
                                            }
                                            StatusBadge(doc.trang_thai_xu_ly)
                                        }
                                    }

                                    Text(
                                        text = doc.trich_yeu,
                                        style = MaterialTheme.typography.bodyMedium.copy(fontSize = 13.sp, lineHeight = 17.sp),
                                        fontWeight = FontWeight.Medium,
                                        maxLines = 3,
                                        overflow = TextOverflow.Ellipsis
                                    )

                                    Text(
                                        text = buildString {
                                            append(doc.don_vi_gui.ifBlank { "Chưa rõ ĐV" })
                                            if (doc.don_vi_thuc_hien.isNotBlank()) append(" → ${doc.don_vi_thuc_hien}")
                                            val dt = doc.ngay_ban_hanh.ifBlank { doc.ngay_nhan_vb }
                                            if (dt.isNotBlank()) append(" • $dt")
                                            if (doc.nguoi_ky.isNotBlank()) append(" • Ký: ${doc.nguoi_ky}")
                                        },
                                        style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        maxLines = 2,
                                        overflow = TextOverflow.Ellipsis
                                    )

                                    if (doc.y_kien_chi_dao.isNotBlank() || doc.ket_qua.isNotBlank() || doc.file_path.isNotBlank()) {
                                        Text(
                                            text = listOfNotNull(
                                                doc.y_kien_chi_dao.takeIf { it.isNotBlank() }?.let { "Chỉ đạo: $it" },
                                                doc.ket_qua.takeIf { it.isNotBlank() }?.let { "KQ: $it" },
                                                doc.file_path.takeIf { it.isNotBlank() }?.let { "Tệp: ${it.substringBefore(" (content://")}" }
                                            ).joinToString(" • "),
                                            style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                                            color = MaterialTheme.colorScheme.secondary,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }

                                    Row(
                                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                                        horizontalArrangement = Arrangement.spacedBy(5.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        if (doc.co_thoi_han == 1) {
                                            SemanticBadge("Hạn: ${doc.ngay_han.ifBlank { doc.han_xu_ly }}", SemanticColors.WarningBg, SemanticColors.WarningFg)
                                        }
                                        if (doc.lien_ket.isNotBlank()) {
                                            SemanticBadge("LK: ${doc.lien_ket}", SemanticColors.NeutralBg, SemanticColors.NeutralFg)
                                        }
                                        CompactActionPill(
                                            label = "Nhắc việc",
                                            icon = Icons.Default.NotificationsActive,
                                            tint = MaterialTheme.colorScheme.primary,
                                            onClick = { viewModel.pushDocToTask(doc) }
                                        )
                                        CompactActionPill(
                                            label = "Liên kết",
                                            icon = Icons.Default.Link,
                                            tint = SemanticColors.InfoFg,
                                            onClick = { viewModel.inspectCrossLinks(doc.so_ky_hieu_vb, "file", doc.id) }
                                        )
                                        CompactActionPill(
                                            label = "Sửa",
                                            icon = Icons.Default.Edit,
                                            tint = MaterialTheme.colorScheme.secondary,
                                            onClick = { editingDoc = doc }
                                        )
                                        CompactActionPill(
                                            label = "Xóa",
                                            icon = Icons.Default.Delete,
                                            tint = MaterialTheme.colorScheme.error,
                                            onClick = { viewModel.deleteDocument(doc.id) }
                                        )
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
private fun FileDocumentEditorDialog(
    initial: DocumentEntity,
    allDocs: List<DocumentEntity>,
    viewModel: MainViewModel,
    onSave: (DocumentEntity) -> Unit,
    onDismiss: () -> Unit
) {
    var phanLoai by remember { mutableStateOf(initial.phan_loai) }
    var loaiVb by remember { mutableStateOf(initial.loai_vb) }
    var doMat by remember { mutableStateOf(initial.do_mat) }
    var soDen by remember { mutableStateOf(initial.so_den) }
    var soDi by remember { mutableStateOf(initial.so_di) }
    var soKyHieu by remember { mutableStateOf(initial.so_ky_hieu_vb) }
    var donViGui by remember { mutableStateOf(initial.don_vi_gui) }
    var donViThucHien by remember { mutableStateOf(initial.don_vi_thuc_hien) }
    var trichYeu by remember { mutableStateOf(initial.trich_yeu) }
    var ngayBanHanh by remember { mutableStateOf(initial.ngay_ban_hanh) }
    var ngayNhan by remember { mutableStateOf(initial.ngay_nhan_vb) }
    var ngayHan by remember { mutableStateOf(initial.ngay_han) }
    var hanXuLy by remember { mutableStateOf(initial.han_xu_ly) }
    var nguoiKy by remember { mutableStateOf(initial.nguoi_ky) }
    var yKien by remember { mutableStateOf(initial.y_kien_chi_dao) }
    var ketQua by remember { mutableStateOf(initial.ket_qua) }
    var trangThai by remember { mutableStateOf(initial.trang_thai_xu_ly) }
    var lienKet by remember { mutableStateOf(initial.lien_ket) }
    var filePath by remember { mutableStateOf(initial.file_path) }
    var coThoiHan by remember { mutableStateOf(initial.co_thoi_han == 1) }

    var showUnitPickerFor by remember { mutableStateOf<String?>(null) }
    var showLinkPicker by remember { mutableStateOf(false) }

    val attachLauncher = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            val fileName = viewModel.getFileDisplayName(uri)
            filePath = "$fileName (${uri})"
            val parsed = DocParser.extractInfoFromFilename(fileName)
            if (soKyHieu.isBlank()) soKyHieu = parsed.soHieu
            if (donViGui.isBlank()) donViGui = parsed.donViBanHanh
            if (ngayBanHanh.isBlank()) ngayBanHanh = parsed.ngayBanHanh
            if (trichYeu.isBlank()) trichYeu = parsed.trichYeu
            loaiVb = parsed.loaiVanBan
            viewModel.showMessage("Đã đính kèm và tự động tách thông tin từ: $fileName")
        }
    }

    if (showUnitPickerFor != null) {
        StandardUnitPickerDialog(
            onSelect = { unit ->
                if (showUnitPickerFor == "gui") donViGui = unit else donViThucHien = unit
            },
            onDismiss = { showUnitPickerFor = null }
        )
    }

    if (showLinkPicker) {
        val currentCodes = lienKet.split(',').map { it.trim() }.filter { it.isNotEmpty() }.toSet()
        DocumentPickerDialog(
            title = "Chọn văn bản liên kết",
            documents = allDocs,
            multiSelect = true,
            initialSelectedCodes = currentCodes,
            onConfirm = { picked ->
                lienKet = picked.mapNotNull { it.so_ky_hieu_vb.ifBlank { null } }.joinToString(", ")
            },
            onDismiss = { showLinkPicker = false }
        )
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth(0.95f)
                .heightIn(max = 720.dp),
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = if (initial.id == 0L) "Thêm văn bản mới" else "Cập nhật văn bản",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.primary
                )
                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))

                Column(
                    modifier = Modifier
                        .weight(1f, fill = false)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedButton(
                        onClick = { attachLauncher.launch(arrayOf("*/*")) },
                        modifier = Modifier.fillMaxWidth().testTag("attach_file_button")
                    ) {
                        Icon(Icons.Default.AttachFile, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(if (filePath.isBlank()) "Chọn tệp đính kèm (tự tách tên file)" else "Tệp: $filePath", maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }

                    Text("Phân loại & Độ mật", style = MaterialTheme.typography.labelMedium)
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("Văn bản Đến", "Văn bản Đi", "Chưa phân loại").forEach { pl ->
                            FilterChip(selected = phanLoai == pl, onClick = { phanLoai = pl }, label = { Text(pl) })
                        }
                    }
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("Không mật", "C - Mật", "B - Tối mật", "A - Tuyệt mật").forEach { dm ->
                            FilterChip(selected = doMat == dm, onClick = { doMat = dm }, label = { Text(dm) })
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = soDen, onValueChange = { soDen = it }, label = { Text("Số đến") }, singleLine = true, modifier = Modifier.weight(1f))
                        OutlinedTextField(value = soDi, onValueChange = { soDi = it }, label = { Text("Số đi") }, singleLine = true, modifier = Modifier.weight(1f))
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(
                            value = soKyHieu,
                            onValueChange = { soKyHieu = it },
                            label = { Text("Số ký hiệu VB") },
                            singleLine = true,
                            modifier = Modifier.weight(1f).testTag("doc_form_skh")
                        )
                        var loaiMenu by remember { mutableStateOf(false) }
                        Box(modifier = Modifier.weight(1f)) {
                            OutlinedButton(
                                onClick = { loaiMenu = true },
                                modifier = Modifier.fillMaxWidth().height(56.dp)
                            ) {
                                Text(loaiVb, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            }
                            DropdownMenu(expanded = loaiMenu, onDismissRequest = { loaiMenu = false }) {
                                DocParser.DANH_SACH_LOAI_VB.forEach { t ->
                                    DropdownMenuItem(text = { Text(t) }, onClick = { loaiVb = t; loaiMenu = false })
                                }
                            }
                        }
                    }

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = donViGui, onValueChange = { donViGui = it }, label = { Text("Đơn vị gửi / Ban hành") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { showUnitPickerFor = "gui" }) { Text("Chọn") }
                    }

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = donViThucHien, onValueChange = { donViThucHien = it }, label = { Text("Đơn vị thực hiện") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { showUnitPickerFor = "thuchien" }) { Text("Chọn") }
                    }

                    OutlinedTextField(
                        value = trichYeu,
                        onValueChange = { trichYeu = it },
                        label = { Text("Trích yếu nội dung *") },
                        minLines = 2,
                        maxLines = 4,
                        modifier = Modifier.fillMaxWidth().testTag("doc_form_trich_yeu")
                    )

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = ngayBanHanh, onValueChange = { ngayBanHanh = it }, label = { Text("Ngày BH (yyyy-MM-dd)") }, singleLine = true, modifier = Modifier.weight(1f))
                        OutlinedTextField(value = ngayNhan, onValueChange = { ngayNhan = it }, label = { Text("Ngày nhận") }, singleLine = true, modifier = Modifier.weight(1f))
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text("Văn bản có thời hạn xử lý", style = MaterialTheme.typography.bodyMedium)
                        Switch(checked = coThoiHan, onCheckedChange = { coThoiHan = it })
                    }

                    if (coThoiHan) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(value = ngayHan, onValueChange = { ngayHan = it }, label = { Text("Ngày hạn") }, singleLine = true, modifier = Modifier.weight(1f))
                            OutlinedTextField(value = hanXuLy, onValueChange = { hanXuLy = it }, label = { Text("Chu kỳ hạn") }, singleLine = true, modifier = Modifier.weight(1f))
                        }
                    }

                    OutlinedTextField(value = nguoiKy, onValueChange = { nguoiKy = it }, label = { Text("Người ký") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    OutlinedTextField(value = yKien, onValueChange = { yKien = it }, label = { Text("Ý kiến chỉ đạo") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    OutlinedTextField(value = ketQua, onValueChange = { ketQua = it }, label = { Text("Kết quả thực hiện") }, singleLine = true, modifier = Modifier.fillMaxWidth())

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = lienKet, onValueChange = { lienKet = it }, label = { Text("Liên kết văn bản") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { showLinkPicker = true }) { Text("Chọn") }
                    }

                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("Chưa thực hiện", "Đang thực hiện", "Đã thực hiện").forEach { st ->
                            FilterChip(selected = trangThai == st, onClick = { trangThai = st }, label = { Text(st) })
                        }
                    }
                }

                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End
                ) {
                    TextButton(onClick = onDismiss) { Text("Hủy") }
                    Spacer(Modifier.width(8.dp))
                    Button(
                        onClick = {
                            if (trichYeu.isBlank()) {
                                viewModel.showMessage("Vui lòng nhập trích yếu văn bản.")
                                return@Button
                            }
                            onSave(
                                initial.copy(
                                    phan_loai = phanLoai,
                                    loai_vb = loaiVb,
                                    do_mat = doMat,
                                    so_den = soDen.trim(),
                                    so_di = soDi.trim(),
                                    so_ky_hieu_vb = soKyHieu.trim(),
                                    don_vi_gui = donViGui.trim(),
                                    don_vi_thuc_hien = donViThucHien.trim(),
                                    trich_yeu = trichYeu.trim(),
                                    ngay_ban_hanh = ngayBanHanh.trim(),
                                    ngay_nhan_vb = ngayNhan.trim(),
                                    ngay_han = ngayHan.trim(),
                                    han_xu_ly = if (coThoiHan) hanXuLy.ifBlank { "01 Lần" } else "Không hạn",
                                    nguoi_ky = nguoiKy.trim(),
                                    y_kien_chi_dao = yKien.trim(),
                                    ket_qua = ketQua.trim(),
                                    trang_thai_xu_ly = trangThai,
                                    lien_ket = lienKet.trim(),
                                    file_path = filePath.trim(),
                                    co_thoi_han = if (coThoiHan) 1 else 0,
                                    nguon = "file"
                                )
                            )
                        },
                        modifier = Modifier.testTag("doc_form_save_button")
                    ) {
                        Text("Lưu văn bản")
                    }
                }
            }
        }
    }
}
