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
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Link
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
import com.example.data.local.TaskDirectiveEntity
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

@Composable
fun TasksScreen(
    uiState: MainUiState,
    viewModel: MainViewModel
) {
    val filter = uiState.taskFilter
    val tasks = uiState.tasks
    var editingTask by remember { mutableStateOf<TaskDirectiveEntity?>(null) }

    val stats = remember(tasks) {
        mapOf(
            "Tất cả" to tasks.size,
            "Hoàn thành" to tasks.count { it.computed.trangThai == "Hoàn thành" },
            "Trong hạn" to tasks.count { it.computed.trangThai == "Trong hạn" },
            "Sắp hạn" to tasks.count { it.computed.trangThai == "Sắp hạn" },
            "Trễ hạn" to tasks.count { it.computed.trangThai == "Trễ hạn" }
        )
    }

    val filtered = remember(tasks, filter) {
        tasks.filter { item ->
            val t = item.task
            val matchKw = filter.keyword.isBlank() ||
                t.noi_dung_chi_dao.contains(filter.keyword, ignoreCase = true) ||
                t.van_ban_chi_dao.contains(filter.keyword, ignoreCase = true) ||
                t.don_vi_duoc_giao.contains(filter.keyword, ignoreCase = true) ||
                t.vb_thuc_hien.contains(filter.keyword, ignoreCase = true) ||
                t.ghi_chu.contains(filter.keyword, ignoreCase = true)
            val matchStatus = filter.statusFilter == "Tất cả" || item.computed.trangThai == filter.statusFilter
            val matchCycle = filter.cycleFilter == "Tất cả" || t.chu_ky.equals(filter.cycleFilter, ignoreCase = true)
            matchKw && matchStatus && matchCycle
        }
    }

    if (editingTask != null) {
        TaskFormDialog(
            initial = editingTask!!,
            allDocs = uiState.allDocs,
            onSave = {
                viewModel.saveTask(it)
                editingTask = null
            },
            onDismiss = { editingTask = null },
            onMessage = { viewModel.showMessage(it) }
        )
    }

    Scaffold(
        floatingActionButton = {
            FloatingActionButton(
                onClick = { editingTask = TaskDirectiveEntity(noi_dung_chi_dao = "") },
                modifier = Modifier.size(48.dp).testTag("add_task_fab")
            ) {
                Icon(Icons.Default.Add, contentDescription = "Thêm nhiệm vụ mới")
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
                    StatSummaryCard("Tổng", (stats["Tất cả"] ?: 0).toString(), MaterialTheme.colorScheme.primary, Modifier.weight(1f)) {
                        viewModel.updateTaskFilter { it.copy(statusFilter = "Tất cả") }
                    }
                    StatSummaryCard("Xong", (stats["Hoàn thành"] ?: 0).toString(), SemanticColors.SuccessFg, Modifier.weight(1f)) {
                        viewModel.updateTaskFilter { it.copy(statusFilter = "Hoàn thành") }
                    }
                    StatSummaryCard("Sắp hạn", (stats["Sắp hạn"] ?: 0).toString(), SemanticColors.WarningFg, Modifier.weight(1f)) {
                        viewModel.updateTaskFilter { it.copy(statusFilter = "Sắp hạn") }
                    }
                    StatSummaryCard("Trễ hạn", (stats["Trễ hạn"] ?: 0).toString(), SemanticColors.DangerFg, Modifier.weight(1f)) {
                        viewModel.updateTaskFilter { it.copy(statusFilter = "Trễ hạn") }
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
                        onValueChange = { kw -> viewModel.updateTaskFilter { it.copy(keyword = kw) } },
                        placeholder = "Tìm nội dung chỉ đạo, số VB, đơn vị...",
                        modifier = Modifier.weight(1f).testTag("tasks_search_input")
                    )
                    Surface(
                        shape = RoundedCornerShape(9.dp),
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        modifier = Modifier
                            .height(38.dp)
                            .clickable { viewModel.exportTasksCsv(filtered.map { it.task }) }
                            .testTag("tasks_export_csv")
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
                    listOf("Tất cả", "Trễ hạn", "Sắp hạn", "Trong hạn", "Hoàn thành").forEach { st ->
                        val cnt = stats[st] ?: 0
                        CompactPillChip(
                            label = "$st ($cnt)",
                            selected = filter.statusFilter == st,
                            onClick = { viewModel.updateTaskFilter { it.copy(statusFilter = st) } }
                        )
                    }
                    listOf("01 Lần", "Hằng tuần", "Hằng tháng", "Hằng quý", "Hằng năm").forEach { ck ->
                        CompactPillChip(
                            label = ck,
                            selected = filter.cycleFilter == ck,
                            onClick = {
                                viewModel.updateTaskFilter {
                                    it.copy(cycleFilter = if (it.cycleFilter == ck) "Tất cả" else ck)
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
                            text = stringResource(R.string.empty_tasks),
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
                        items(filtered, key = { it.task.id }) { item ->
                            val t = item.task
                            val c = item.computed
                            Card(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { editingTask = t }
                                    .testTag("task_card_${t.id}"),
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
                                        Row(
                                            horizontalArrangement = Arrangement.spacedBy(5.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            modifier = Modifier.weight(1f)
                                        ) {
                                            SemanticBadge("#${t.stt}", SemanticColors.NeutralBg, SemanticColors.NeutralFg)
                                            SemanticBadge(t.chu_ky, SemanticColors.InfoBg, SemanticColors.InfoFg)
                                            if (t.van_ban_chi_dao.isNotBlank()) {
                                                Text(
                                                    text = t.van_ban_chi_dao,
                                                    style = MaterialTheme.typography.labelMedium.copy(fontSize = 11.5.sp),
                                                    color = MaterialTheme.colorScheme.primary,
                                                    fontWeight = FontWeight.Bold,
                                                    maxLines = 1,
                                                    overflow = TextOverflow.Ellipsis
                                                )
                                            }
                                        }
                                        StatusBadge(c.trangThai)
                                    }

                                    Text(
                                        text = t.noi_dung_chi_dao,
                                        style = MaterialTheme.typography.bodyMedium.copy(fontSize = 13.sp, lineHeight = 17.sp),
                                        fontWeight = FontWeight.SemiBold,
                                        maxLines = 3,
                                        overflow = TextOverflow.Ellipsis
                                    )

                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        horizontalArrangement = Arrangement.SpaceBetween,
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        Text(
                                            text = "ĐV: ${t.don_vi_duoc_giao.ifBlank { "—" }} • ${t.tien_do}",
                                            style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis,
                                            modifier = Modifier.weight(1f)
                                        )
                                        Spacer(Modifier.width(6.dp))
                                        Text(
                                            text = c.hanHienThi,
                                            style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.sp),
                                            color = when (c.trangThai) {
                                                "Trễ hạn" -> SemanticColors.DangerFg
                                                "Sắp hạn" -> SemanticColors.WarningFg
                                                "Hoàn thành" -> SemanticColors.SuccessFg
                                                else -> SemanticColors.InfoFg
                                            },
                                            fontWeight = FontWeight.Bold,
                                            maxLines = 1
                                        )
                                    }

                                    if (t.vb_thuc_hien.isNotBlank() || t.ghi_chu.isNotBlank()) {
                                        Text(
                                            text = listOfNotNull(
                                                t.vb_thuc_hien.takeIf { it.isNotBlank() }?.let { "Triển khai: $it" },
                                                t.ghi_chu.takeIf { it.isNotBlank() }?.let { "Ghi chú: $it" }
                                            ).joinToString(" • "),
                                            style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                                            color = if (t.vb_thuc_hien.isNotBlank()) SemanticColors.SuccessFg else MaterialTheme.colorScheme.secondary,
                                            maxLines = 2,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }

                                    Row(
                                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                                        horizontalArrangement = Arrangement.spacedBy(5.dp),
                                        verticalAlignment = Alignment.CenterVertically
                                    ) {
                                        if (t.tien_do != "Đã thực hiện") {
                                            CompactActionPill(
                                                label = "Hoàn thành",
                                                icon = Icons.Default.CheckCircle,
                                                tint = SemanticColors.SuccessFg,
                                                onClick = { viewModel.saveTask(t.copy(tien_do = "Đã thực hiện")) }
                                            )
                                        }
                                        CompactActionPill(
                                            label = "Sửa",
                                            icon = Icons.Default.Edit,
                                            tint = MaterialTheme.colorScheme.secondary,
                                            onClick = { editingTask = t }
                                        )
                                        if (t.van_ban_chi_dao.isNotBlank()) {
                                            CompactActionPill(
                                                label = "Liên kết",
                                                icon = Icons.Default.Link,
                                                tint = SemanticColors.InfoFg,
                                                onClick = { viewModel.inspectCrossLinks(t.van_ban_chi_dao, "tasks", t.id) }
                                            )
                                        }
                                        CompactActionPill(
                                            label = "Xóa",
                                            icon = Icons.Default.Delete,
                                            tint = MaterialTheme.colorScheme.error,
                                            onClick = { viewModel.deleteTask(t.id) }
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
private fun TaskFormDialog(
    initial: TaskDirectiveEntity,
    allDocs: List<DocumentEntity>,
    onSave: (TaskDirectiveEntity) -> Unit,
    onDismiss: () -> Unit,
    onMessage: (String) -> Unit
) {
    var noiDung by remember { mutableStateOf(initial.noi_dung_chi_dao) }
    var vanBanChiDao by remember { mutableStateOf(initial.van_ban_chi_dao) }
    var donVi by remember { mutableStateOf(initial.don_vi_duoc_giao) }
    var thoiHan by remember { mutableStateOf(initial.thoi_han) }
    var chuKy by remember { mutableStateOf(initial.chu_ky) }
    var tienDo by remember { mutableStateOf(initial.tien_do) }
    var vbThucHien by remember { mutableStateOf(initial.vb_thuc_hien) }
    var ghiChu by remember { mutableStateOf(initial.ghi_chu) }

    var showUnitPicker by remember { mutableStateOf(false) }
    var docPickerTarget by remember { mutableStateOf<String?>(null) }

    if (showUnitPicker) {
        StandardUnitPickerDialog(onSelect = { donVi = it }, onDismiss = { showUnitPicker = false })
    }
    if (docPickerTarget != null) {
        DocumentPickerDialog(
            title = if (docPickerTarget == "chidao") "Chọn VB chỉ đạo" else "Chọn VB triển khai",
            documents = allDocs,
            multiSelect = false,
            onConfirm = { picked ->
                picked.firstOrNull()?.let { d ->
                    val code = d.so_ky_hieu_vb.ifBlank { d.so_den }
                    if (docPickerTarget == "chidao") {
                        vanBanChiDao = code
                        if (noiDung.isBlank()) noiDung = d.trich_yeu
                    } else {
                        vbThucHien = code
                    }
                }
            },
            onDismiss = { docPickerTarget = null }
        )
    }

    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(
            modifier = Modifier.fillMaxWidth(0.95f).heightIn(max = 700.dp),
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = if (initial.id == 0L) "Thêm nhiệm vụ chỉ đạo mới" else "Cập nhật nhiệm vụ #${initial.stt}",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.primary
                )
                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))

                Column(
                    modifier = Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    OutlinedTextField(
                        value = noiDung,
                        onValueChange = { noiDung = it },
                        label = { Text("Nội dung chỉ đạo / Nhiệm vụ *") },
                        minLines = 2,
                        modifier = Modifier.fillMaxWidth().testTag("task_form_content")
                    )

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = vanBanChiDao, onValueChange = { vanBanChiDao = it }, label = { Text("Văn bản chỉ đạo") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { docPickerTarget = "chidao" }) { Text("Chọn VB") }
                    }

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = donVi, onValueChange = { donVi = it }, label = { Text("Đơn vị được giao") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { showUnitPicker = true }) { Text("Chọn") }
                    }

                    OutlinedTextField(
                        value = thoiHan,
                        onValueChange = { thoiHan = it },
                        label = { Text("Thời hạn (dd/MM/yyyy hoặc 'Thứ sáu', 'Ngày 15 hàng tháng')") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth().testTag("task_form_deadline")
                    )

                    Text("Chu kỳ thực hiện", style = MaterialTheme.typography.labelMedium)
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("01 Lần", "Hằng tuần", "Hằng tháng", "Hằng quý", "Hằng năm").forEach { ck ->
                            FilterChip(selected = chuKy == ck, onClick = { chuKy = ck }, label = { Text(ck) })
                        }
                    }

                    Text("Tiến độ", style = MaterialTheme.typography.labelMedium)
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("Chưa thực hiện", "Đang thực hiện", "Đã thực hiện").forEach { td ->
                            FilterChip(selected = tienDo == td, onClick = { tienDo = td }, label = { Text(td) })
                        }
                    }

                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedTextField(value = vbThucHien, onValueChange = { vbThucHien = it }, label = { Text("Văn bản triển khai") }, singleLine = true, modifier = Modifier.weight(1f))
                        TextButton(onClick = { docPickerTarget = "thuchien" }) { Text("Chọn VB") }
                    }

                    OutlinedTextField(value = ghiChu, onValueChange = { ghiChu = it }, label = { Text("Ghi chú") }, minLines = 2, modifier = Modifier.fillMaxWidth())
                }

                HorizontalDivider(modifier = Modifier.padding(vertical = 8.dp))
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    TextButton(onClick = onDismiss) { Text("Hủy") }
                    Spacer(Modifier.width(8.dp))
                    Button(
                        onClick = {
                            if (noiDung.isBlank()) {
                                onMessage("Vui lòng nhập nội dung chỉ đạo.")
                                return@Button
                            }
                            onSave(
                                initial.copy(
                                    noi_dung_chi_dao = noiDung.trim(),
                                    van_ban_chi_dao = vanBanChiDao.trim(),
                                    don_vi_duoc_giao = donVi.trim(),
                                    thoi_han = thoiHan.trim(),
                                    chu_ky = chuKy,
                                    tien_do = tienDo,
                                    vb_thuc_hien = vbThucHien.trim(),
                                    ghi_chu = ghiChu.trim()
                                )
                            )
                        },
                        modifier = Modifier.testTag("task_form_save")
                    ) {
                        Text("Lưu nhiệm vụ")
                    }
                }
            }
        }
    }
}
