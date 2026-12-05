package com.example.ui.screens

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
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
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
import com.example.data.local.AppraisalEntity
import com.example.data.local.AppraisalRound
import com.example.data.local.DocumentEntity
import com.example.ui.MainUiState
import com.example.ui.MainViewModel
import com.example.ui.components.CompactActionPill
import com.example.ui.components.CompactPillChip
import com.example.ui.components.CompactSearchField
import com.example.ui.components.DocumentPickerDialog
import com.example.ui.components.SemanticBadge
import com.example.ui.components.StandardUnitPickerDialog
import com.example.ui.components.StatSummaryCard
import com.example.ui.components.StatusBadge
import com.example.ui.theme.SemanticColors
import kotlinx.serialization.json.Json
import java.time.LocalDate
import java.time.format.DateTimeFormatter

private val roundJson = Json { ignoreUnknownKeys = true }

private fun decodeRounds(raw: String): List<AppraisalRound> = try {
    if (raw.isBlank()) emptyList() else roundJson.decodeFromString<List<AppraisalRound>>(raw)
} catch (_: Exception) {
    emptyList()
}

@Composable
fun AppraisalScreen(
    uiState: MainUiState,
    viewModel: MainViewModel
) {
    val filter = uiState.appraisalFilter
    val items = uiState.appraisals
    var editingItem by remember { mutableStateOf<AppraisalEntity?>(null) }
    var roundDialogItem by remember { mutableStateOf<AppraisalEntity?>(null) }

    val stats = remember(items) {
        val total = items.size
        val doing = items.count { it.trang_thai.contains("Đang thẩm định", ignoreCase = true) }
        val returned = items.count { it.trang_thai.contains("Đã trả", ignoreCase = true) }
        val issued = items.count { it.trang_thai.contains("ban hành", ignoreCase = true) || it.trang_thai.contains("thông qua", ignoreCase = true) }
        listOf(total, doing, returned, issued)
    }

    val filtered = remember(items, filter) {
        items.filter { a ->
            val matchKw = filter.keyword.isBlank() ||
                a.ma_ho_so.contains(filter.keyword, ignoreCase = true) ||
                a.ten_van_ban.contains(filter.keyword, ignoreCase = true) ||
                a.don_vi_gui.contains(filter.keyword, ignoreCase = true) ||
                a.chuyen_vien_thu_ly.contains(filter.keyword, ignoreCase = true) ||
                a.so_van_ban_chinh_thuc.contains(filter.keyword, ignoreCase = true)
            val matchStatus = when (filter.trangThai) {
                "Tất cả" -> true
                "Đang thẩm định" -> a.trang_thai.contains("Đang thẩm định", ignoreCase = true)
                "Đã trả" -> a.trang_thai.contains("Đã trả", ignoreCase = true)
                else -> a.trang_thai == filter.trangThai
            }
            val matchRound = when (filter.roundFilter) {
                "Tất cả" -> true
                "Lần 1" -> a.so_lan_tham_dinh == 1
                "Lần 2" -> a.so_lan_tham_dinh == 2
                else -> a.so_lan_tham_dinh >= 3
            }
            matchKw && matchStatus && matchRound
        }
    }

    if (editingItem != null) {
        AppraisalFormDialog(
            initial = editingItem!!,
            allDocs = uiState.allDocs,
            onSave = {
                viewModel.saveAppraisal(it)
                editingItem = null
            },
            onDismiss = { editingItem = null },
            onMessage = { viewModel.showMessage(it) }
        )
    }

    if (roundDialogItem != null) {
        val current = items.firstOrNull { it.id == roundDialogItem!!.id } ?: roundDialogItem!!
        AppraisalRoundsDialog(
            item = current,
            onAddRound = { roundNum, action, dateStr, handler, opinion, offCode, offDate, offFile ->
                viewModel.addAppraisalRound(current.id, roundNum, action, dateStr, handler, opinion, offCode, offDate, offFile)
            },
            onDismiss = { roundDialogItem = null }
        )
    }

    Scaffold(
        floatingActionButton = {
            FloatingActionButton(
                onClick = {
                    val today = LocalDate.now().format(DateTimeFormatter.ofPattern("dd/MM/yyyy"))
                    editingItem = AppraisalEntity(ten_van_ban = "", ngay_gui_lan_dau = today)
                },
                modifier = Modifier.size(48.dp).testTag("add_appraisal_fab")
            ) {
                Icon(Icons.Default.Add, contentDescription = "Tạo hồ sơ thẩm định")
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
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    StatSummaryCard("Tổng", stats[0].toString(), MaterialTheme.colorScheme.primary, Modifier.weight(1f)) {
                        viewModel.updateAppraisalFilter { it.copy(trangThai = "Tất cả") }
                    }
                    StatSummaryCard("Đang TĐ", stats[1].toString(), SemanticColors.InfoFg, Modifier.weight(1f)) {
                        viewModel.updateAppraisalFilter { it.copy(trangThai = "Đang thẩm định") }
                    }
                    StatSummaryCard("Sửa lại", stats[2].toString(), SemanticColors.DangerFg, Modifier.weight(1f)) {
                        viewModel.updateAppraisalFilter { it.copy(trangThai = "Đã trả") }
                    }
                    StatSummaryCard("Xong", stats[3].toString(), SemanticColors.SuccessFg, Modifier.weight(1f)) {
                        viewModel.updateAppraisalFilter { it.copy(trangThai = "Đã ban hành chính thức") }
                    }
                }

                Spacer(Modifier.height(6.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    CompactSearchField(
                        value = filter.keyword,
                        onValueChange = { kw -> viewModel.updateAppraisalFilter { it.copy(keyword = kw) } },
                        placeholder = "Tìm số đề nghị, tên VB, chuyên viên...",
                        modifier = Modifier.weight(1f).testTag("appraisal_search_input")
                    )
                    Surface(
                        shape = RoundedCornerShape(9.dp),
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        modifier = Modifier
                            .height(38.dp)
                            .clickable { viewModel.exportAppraisalsCsv(filtered) }
                            .testTag("appraisal_export_csv")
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
                }

                Spacer(Modifier.height(5.dp))
                Row(
                    modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(5.dp)
                ) {
                    listOf("Tất cả", "Đang thẩm định", "Đã trả", "Đã thông qua", "Đã ban hành chính thức").forEach { st ->
                        CompactPillChip(
                            label = st,
                            selected = filter.trangThai == st,
                            onClick = { viewModel.updateAppraisalFilter { it.copy(trangThai = st) } }
                        )
                    }
                    listOf("Lần 1", "Lần 2", "Lần 3+").forEach { rf ->
                        CompactPillChip(
                            label = rf,
                            selected = filter.roundFilter == rf,
                            onClick = {
                                viewModel.updateAppraisalFilter {
                                    it.copy(roundFilter = if (it.roundFilter == rf) "Tất cả" else rf)
                                }
                            },
                            accentColor = MaterialTheme.colorScheme.secondary
                        )
                    }
                }

                Spacer(Modifier.height(6.dp))

                if (filtered.isEmpty()) {
                    Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                        Text(
                            text = stringResource(R.string.empty_appraisal),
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
                        items(filtered, key = { it.id }) { item ->
                            Card(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { roundDialogItem = item }
                                    .testTag("appraisal_card_${item.id}"),
                                shape = RoundedCornerShape(10.dp),
                                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
                            ) {
                                Column(
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
                                    verticalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Row(horizontalArrangement = Arrangement.spacedBy(5.dp), verticalAlignment = Alignment.CenterVertically) {
                                            SemanticBadge(item.ma_ho_so, SemanticColors.InfoBg, SemanticColors.InfoFg)
                                            SemanticBadge("Lần ${item.so_lan_tham_dinh}", SemanticColors.PurpleBg, SemanticColors.PurpleFg)
                                        }
                                        StatusBadge(item.trang_thai)
                                    }

                                    Text(
                                        text = item.ten_van_ban,
                                        style = MaterialTheme.typography.bodyMedium.copy(fontSize = 13.sp, lineHeight = 17.sp),
                                        fontWeight = FontWeight.SemiBold,
                                        maxLines = 2,
                                        overflow = TextOverflow.Ellipsis
                                    )

                                    Text(
                                        text = buildString {
                                            append(item.don_vi_gui.ifBlank { "Chưa rõ ĐV" })
                                            if (item.chuyen_vien_thu_ly.isNotBlank()) append(" • TL: ${item.chuyen_vien_thu_ly}")
                                            if (item.ngay_gui_lan_dau.isNotBlank()) append(" • Gửi: ${item.ngay_gui_lan_dau}")
                                            if (item.han_tham_dinh.isNotBlank()) append(" • Hạn: ${item.han_tham_dinh}")
                                        },
                                        style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        maxLines = 2,
                                        overflow = TextOverflow.Ellipsis
                                    )

                                    if (item.so_van_ban_chinh_thuc.isNotBlank() || item.so_ky_hieu_nguon.isNotBlank()) {
                                        Text(
                                            text = buildString {
                                                if (item.so_ky_hieu_nguon.isNotBlank()) append("VB nguồn: ${item.so_ky_hieu_nguon}")
                                                if (item.so_van_ban_chinh_thuc.isNotBlank()) {
                                                    if (isNotEmpty()) append(" • ")
                                                    append("Chính thức: ${item.so_van_ban_chinh_thuc} (${item.ngay_ban_hanh_chinh_thuc})")
                                                }
                                            },
                                            style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.sp),
                                            color = if (item.so_van_ban_chinh_thuc.isNotBlank()) SemanticColors.SuccessFg else MaterialTheme.colorScheme.primary,
                                            fontWeight = FontWeight.SemiBold,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }

                                    if (item.y_kien_tham_dinh.isNotBlank()) {
                                        Text(
                                            text = "Ý kiến: ${item.y_kien_tham_dinh}",
                                            style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.5.sp),
                                            maxLines = 2,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }

                                    Row(
                                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                                        horizontalArrangement = Arrangement.spacedBy(5.dp)
                                    ) {
                                        CompactActionPill(
                                            label = "Vòng & Xử lý",
                                            icon = Icons.Default.History,
                                            tint = MaterialTheme.colorScheme.primary,
                                            onClick = { roundDialogItem = item }
                                        )
                                        CompactActionPill(
                                            label = "Sửa",
                                            icon = Icons.Default.Edit,
                                            tint = MaterialTheme.colorScheme.secondary,
                                            onClick = { editingItem = item }
                                        )
                                        CompactActionPill(
                                            label = "Nhắc việc",
                                            icon = Icons.Default.NotificationsActive,
                                            tint = SemanticColors.WarningFg,
                                            onClick = { viewModel.pushAppraisalToTask(item) }
                                        )
                                        val linkCode = item.so_van_ban_chinh_thuc.ifBlank { item.so_ky_hieu_nguon }
                                        if (linkCode.isNotBlank()) {
                                            CompactActionPill(
                                                label = "Liên kết",
                                                icon = Icons.Default.Link,
                                                tint = SemanticColors.InfoFg,
                                                onClick = { viewModel.inspectCrossLinks(linkCode, "appraisal", item.id) }
                                            )
                                        }
                                        CompactActionPill(
                                            label = "Xóa",
                                            icon = Icons.Default.Delete,
                                            tint = MaterialTheme.colorScheme.error,
                                            onClick = { viewModel.deleteAppraisal(item.id) }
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
private fun AppraisalFormDialog(
    initial: AppraisalEntity,
    allDocs: List<DocumentEntity>,
    onSave: (AppraisalEntity) -> Unit,
    onDismiss: () -> Unit,
    onMessage: (String) -> Unit
) {
    var maHoSo by remember { mutableStateOf(initial.ma_ho_so) }
    var tenVanBan by remember { mutableStateOf(initial.ten_van_ban) }
    var donViGui by remember { mutableStateOf(initial.don_vi_gui) }
    var soKyHieuNguon by remember { mutableStateOf(initial.so_ky_hieu_nguon) }
    var ngayGui by remember { mutableStateOf(initial.ngay_gui_lan_dau) }
    var hanThamDinh by remember { mutableStateOf(initial.han_tham_dinh) }
    var chuyenVien by remember { mutableStateOf(initial.chuyen_vien_thu_ly) }
    var yKien by remember { mutableStateOf(initial.y_kien_tham_dinh) }

    var showUnitPicker by remember { mutableStateOf(false) }
    var showDocPicker by remember { mutableStateOf(false) }

    if (showUnitPicker) {
        StandardUnitPickerDialog(onSelect = { donViGui = it }, onDismiss = { showUnitPicker = false })
    }
    if (showDocPicker) {
        DocumentPickerDialog(
            title = "Chọn VB nguồn (Web / File)",
            documents = allDocs,
            multiSelect = false,
            onConfirm = { picked ->
                picked.firstOrNull()?.let { d ->
                    soKyHieuNguon = d.so_ky_hieu_vb
                    if (tenVanBan.isBlank()) tenVanBan = d.trich_yeu
                    if (donViGui.isBlank()) donViGui = d.don_vi_gui
                }
            },
            onDismiss = { showDocPicker = false }
        )
    }

    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.94f).heightIn(max = 680.dp),
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = if (initial.id == 0L) "Tạo hồ sơ thẩm định mới" else "Sửa hồ sơ ${initial.ma_ho_so}",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.primary
                )
                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                Column(
                    modifier = Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedTextField(value = maHoSo, onValueChange = { maHoSo = it }, label = { Text("Số đề nghị / Mã hồ sơ (để trống tự sinh)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    OutlinedTextField(value = tenVanBan, onValueChange = { tenVanBan = it }, label = { Text("Tên văn bản / Dự thảo *") }, minLines = 2, modifier = Modifier.fillMaxWidth().testTag("appraisal_form_title"))
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = donViGui, onValueChange = { donViGui = it }, label = { Text("Đơn vị gửi đề nghị") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { showUnitPicker = true }) { Text("Chọn") }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = soKyHieuNguon, onValueChange = { soKyHieuNguon = it }, label = { Text("Số ký hiệu VB nguồn") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { showDocPicker = true }) { Text("Chọn VB") }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = ngayGui, onValueChange = { ngayGui = it }, label = { Text("Ngày gửi (dd/MM/yyyy)") }, singleLine = true, modifier = Modifier.weight(1f))
                        OutlinedTextField(value = hanThamDinh, onValueChange = { hanThamDinh = it }, label = { Text("Hạn thẩm định") }, singleLine = true, modifier = Modifier.weight(1f))
                    }
                    OutlinedTextField(value = chuyenVien, onValueChange = { chuyenVien = it }, label = { Text("Cán bộ thụ lý") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                    OutlinedTextField(value = yKien, onValueChange = { yKien = it }, label = { Text("Ý kiến thẩm định") }, minLines = 2, modifier = Modifier.fillMaxWidth())
                }
                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    TextButton(onClick = onDismiss) { Text("Hủy") }
                    Spacer(Modifier.width(8.dp))
                    Button(
                        onClick = {
                            if (tenVanBan.isBlank()) {
                                onMessage("Vui lòng nhập tên văn bản / dự thảo.")
                                return@Button
                            }
                            onSave(
                                initial.copy(
                                    ma_ho_so = maHoSo.trim(),
                                    ten_van_ban = tenVanBan.trim(),
                                    don_vi_gui = donViGui.trim(),
                                    so_ky_hieu_nguon = soKyHieuNguon.trim(),
                                    ngay_gui_lan_dau = ngayGui.trim(),
                                    han_tham_dinh = hanThamDinh.trim(),
                                    chuyen_vien_thu_ly = chuyenVien.trim(),
                                    y_kien_tham_dinh = yKien.trim()
                                )
                            )
                        },
                        modifier = Modifier.testTag("appraisal_form_save")
                    ) {
                        Text("Lưu hồ sơ")
                    }
                }
            }
        }
    }
}

@Composable
private fun AppraisalRoundsDialog(
    item: AppraisalEntity,
    onAddRound: (Int, String, String, String, String, String, String, String) -> Unit,
    onDismiss: () -> Unit
) {
    val rounds = remember(item.lich_su_tham_dinh) { decodeRounds(item.lich_su_tham_dinh) }
    val today = remember { LocalDate.now().format(DateTimeFormatter.ofPattern("dd/MM/yyyy")) }

    var roundNum by remember { mutableIntStateOf(item.so_lan_tham_dinh + 1) }
    var action by remember { mutableStateOf("Đã trả lần $roundNum (Yêu cầu chỉnh sửa)") }
    var dateStr by remember { mutableStateOf(today) }
    var handler by remember { mutableStateOf(item.chuyen_vien_thu_ly.ifBlank { "Lê Minh Hoàng" }) }
    var opinion by remember { mutableStateOf("") }
    var officialCode by remember { mutableStateOf(item.so_van_ban_chinh_thuc) }
    var officialDate by remember { mutableStateOf(item.ngay_ban_hanh_chinh_thuc.ifBlank { today }) }

    val actions = listOf(
        "Gửi thẩm định lần $roundNum",
        "Đã trả lần $roundNum (Yêu cầu chỉnh sửa)",
        "Đã thông qua",
        "Đã ban hành chính thức"
    )

    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.95f).heightIn(max = 720.dp),
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = "Lịch sử thẩm định: ${item.ma_ho_so}",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.primary
                )
                Text(
                    text = item.ten_van_ban,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2
                )
                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))

                Column(
                    modifier = Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    rounds.forEach { r ->
                        Surface(
                            shape = MaterialTheme.shapes.small,
                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text("Lần ${r.lan}", style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Bold)
                                    StatusBadge(r.ket_qua)
                                }
                                Text(
                                    text = "Gửi: ${r.ngay_gui.ifBlank { "—" }} • Trả: ${r.ngay_tra.ifBlank { "—" }} • Xử lý: ${r.nguoi_xu_ly.ifBlank { "—" }}",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                if (r.y_kien.isNotBlank()) {
                                    Text(r.y_kien, style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }

                    HorizontalDivider(modifier = Modifier.padding(vertical = 6.dp))
                    Text("Cập nhật bước / vòng mới", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("Lần:", style = MaterialTheme.typography.labelLarge)
                        listOf(1, 2, 3, 4).forEach { n ->
                            FilterChip(
                                selected = roundNum == n,
                                onClick = {
                                    roundNum = n
                                    if (action.contains("Gửi")) action = "Gửi thẩm định lần $n"
                                    else if (action.contains("Đã trả")) action = "Đã trả lần $n (Yêu cầu chỉnh sửa)"
                                },
                                label = { Text("$n") }
                            )
                        }
                    }

                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        actions.forEach { act ->
                            FilterChip(selected = action == act, onClick = { action = act }, label = { Text(act) })
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = dateStr, onValueChange = { dateStr = it }, label = { Text("Ngày thực hiện") }, singleLine = true, modifier = Modifier.weight(1f))
                        OutlinedTextField(value = handler, onValueChange = { handler = it }, label = { Text("Người xử lý") }, singleLine = true, modifier = Modifier.weight(1f))
                    }

                    OutlinedTextField(value = opinion, onValueChange = { opinion = it }, label = { Text("Ý kiến thẩm định / Lý do") }, minLines = 2, modifier = Modifier.fillMaxWidth())

                    if (action == "Đã ban hành chính thức") {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            OutlinedTextField(value = officialCode, onValueChange = { officialCode = it }, label = { Text("Số VB chính thức") }, singleLine = true, modifier = Modifier.weight(1f))
                            OutlinedTextField(value = officialDate, onValueChange = { officialDate = it }, label = { Text("Ngày ban hành") }, singleLine = true, modifier = Modifier.weight(1f))
                        }
                    }
                }

                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    TextButton(onClick = onDismiss) { Text("Đóng") }
                    Spacer(Modifier.width(8.dp))
                    Button(
                        onClick = {
                            onAddRound(roundNum, action, dateStr, handler, opinion, officialCode, officialDate, "")
                            onDismiss()
                        },
                        modifier = Modifier.testTag("appraisal_add_round_save")
                    ) {
                        Text("Cập nhật vòng")
                    }
                }
            }
        }
    }
}
