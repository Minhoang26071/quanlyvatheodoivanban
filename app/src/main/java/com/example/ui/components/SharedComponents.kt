package com.example.ui.components

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountTree
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.CloudDownload
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.FolderOpen
import androidx.compose.material.icons.filled.Gavel
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.data.local.DocumentEntity
import com.example.data.repository.CrossModuleLink
import com.example.data.sync.GitHubDatabaseSync
import com.example.domain.parser.DocParser
import com.example.ui.theme.BeVietnamPro
import com.example.ui.theme.SemanticColors

@Composable
fun CompactSearchField(
    value: String,
    onValueChange: (String) -> Unit,
    placeholder: String,
    modifier: Modifier = Modifier,
    onSearchAction: (() -> Unit)? = null
) {
    Surface(
        modifier = modifier.height(38.dp),
        shape = RoundedCornerShape(10.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.65f))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = Icons.Default.Search,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(16.dp)
            )
            Spacer(Modifier.width(6.dp))
            Box(
                modifier = Modifier.weight(1f),
                contentAlignment = Alignment.CenterStart
            ) {
                if (value.isEmpty()) {
                    Text(
                        text = placeholder,
                        style = MaterialTheme.typography.bodySmall.copy(fontSize = 12.sp),
                        color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.8f),
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                BasicTextField(
                    value = value,
                    onValueChange = onValueChange,
                    singleLine = true,
                    textStyle = TextStyle(
                        fontFamily = BeVietnamPro,
                        fontSize = 13.sp,
                        color = MaterialTheme.colorScheme.onSurface
                    ),
                    cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                    keyboardOptions = KeyboardOptions(
                        imeAction = if (onSearchAction != null) ImeAction.Search else ImeAction.Done
                    ),
                    keyboardActions = KeyboardActions(
                        onSearch = { onSearchAction?.invoke() },
                        onDone = { onSearchAction?.invoke() }
                    ),
                    modifier = Modifier.fillMaxWidth()
                )
            }
            if (value.isNotEmpty()) {
                Box(
                    modifier = Modifier
                        .size(26.dp)
                        .clickable { onValueChange("") },
                    contentAlignment = Alignment.Center
                ) {
                    Icon(
                        imageVector = Icons.Default.Clear,
                        contentDescription = "Xóa tìm kiếm",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(15.dp)
                    )
                }
            }
        }
    }
}

@Composable
fun CompactPillChip(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    accentColor: Color = MaterialTheme.colorScheme.primary
) {
    Surface(
        modifier = modifier
            .height(27.dp)
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(8.dp),
        color = if (selected) accentColor.copy(alpha = 0.14f) else MaterialTheme.colorScheme.surface,
        border = BorderStroke(
            width = 1.dp,
            color = if (selected) accentColor else MaterialTheme.colorScheme.outline.copy(alpha = 0.45f)
        )
    ) {
        Box(
            modifier = Modifier.padding(horizontal = 9.dp),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium.copy(fontSize = 11.sp),
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                color = if (selected) accentColor else MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1
            )
        }
    }
}

@Composable
fun CompactActionPill(
    label: String,
    icon: ImageVector? = null,
    tint: Color = MaterialTheme.colorScheme.primary,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier
            .height(26.dp)
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(7.dp),
        color = tint.copy(alpha = 0.09f),
        border = BorderStroke(0.75.dp, tint.copy(alpha = 0.25f))
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 7.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(3.dp)
        ) {
            if (icon != null) {
                Icon(icon, contentDescription = label, tint = tint, modifier = Modifier.size(13.dp))
            }
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall.copy(fontSize = 11.sp),
                color = tint,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1
            )
        }
    }
}

@Composable
fun SemanticBadge(
    text: String,
    bgColor: Color,
    fgColor: Color,
    modifier: Modifier = Modifier
) {
    Surface(
        modifier = modifier,
        color = bgColor,
        shape = RoundedCornerShape(5.dp)
    ) {
        Text(
            text = text,
            color = fgColor,
            style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.5.sp),
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp)
        )
    }
}

@Composable
fun SecurityBadge(doMat: String, modifier: Modifier = Modifier) {
    val (bg, fg) = when {
        doMat.contains("A", ignoreCase = true) || doMat.contains("Tuyệt mật", ignoreCase = true) ->
            SemanticColors.DangerBg to SemanticColors.DangerFg
        doMat.contains("B", ignoreCase = true) || doMat.contains("Tối mật", ignoreCase = true) ->
            SemanticColors.OrangeBg to SemanticColors.OrangeFg
        doMat.contains("C", ignoreCase = true) || (doMat.contains("Mật", ignoreCase = true) && !doMat.contains("Không", ignoreCase = true)) ->
            SemanticColors.InfoBg to SemanticColors.InfoFg
        else -> SemanticColors.NeutralBg to SemanticColors.NeutralFg
    }
    SemanticBadge(text = doMat.ifBlank { "Không mật" }, bgColor = bg, fgColor = fg, modifier = modifier)
}

@Composable
fun StatusBadge(status: String, modifier: Modifier = Modifier) {
    val (bg, fg) = when {
        status.contains("Hoàn thành", ignoreCase = true) ||
            status.contains("Đã thực hiện", ignoreCase = true) ||
            status.contains("Còn hiệu lực", ignoreCase = true) ||
            status.contains("Đã thông qua", ignoreCase = true) ||
            status.contains("Đã ban hành", ignoreCase = true) ||
            status.contains("Thành công", ignoreCase = true) ->
            SemanticColors.SuccessBg to SemanticColors.SuccessFg

        status.contains("Trễ hạn", ignoreCase = true) ||
            status.contains("Hết hiệu lực", ignoreCase = true) ||
            status.contains("Yêu cầu chỉnh sửa", ignoreCase = true) ||
            status.contains("Đã trả", ignoreCase = true) ->
            SemanticColors.DangerBg to SemanticColors.DangerFg

        status.contains("Sắp hạn", ignoreCase = true) ||
            status.contains("Có hạn", ignoreCase = true) ||
            status.contains("Sửa đổi", ignoreCase = true) ||
            status.contains("Đang thực hiện", ignoreCase = true) ->
            SemanticColors.WarningBg to SemanticColors.WarningFg

        status.contains("Trong hạn", ignoreCase = true) ||
            status.contains("Đang xử lý", ignoreCase = true) ||
            status.contains("Đang thẩm định", ignoreCase = true) ->
            SemanticColors.InfoBg to SemanticColors.InfoFg

        else -> SemanticColors.NeutralBg to SemanticColors.NeutralFg
    }
    SemanticBadge(text = status.ifBlank { "Chưa xác định" }, bgColor = bg, fgColor = fg, modifier = modifier)
}

@Composable
fun StatSummaryCard(
    label: String,
    value: String,
    accentColor: Color,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null
) {
    Surface(
        modifier = modifier.then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier),
        shape = RoundedCornerShape(9.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, accentColor.copy(alpha = 0.28f))
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.5.sp),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f, fill = false)
            )
            Spacer(Modifier.width(4.dp))
            Text(
                text = value,
                style = MaterialTheme.typography.titleSmall,
                color = accentColor,
                fontWeight = FontWeight.Bold
            )
        }
    }
}

@Composable
fun GitHubSyncDialog(
    initialUrl: String,
    isSyncing: Boolean,
    lastStatusMsg: String?,
    onSyncGithub: (url: String, token: String?) -> Unit,
    onPickLocalDb: () -> Unit,
    onDismiss: () -> Unit
) {
    var urlText by remember(initialUrl) {
        mutableStateOf(initialUrl.ifBlank { GitHubDatabaseSync.DEFAULT_GITHUB_DB_URL })
    }
    var tokenText by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
        icon = { Icon(Icons.Default.CloudDownload, contentDescription = null, tint = MaterialTheme.colorScheme.primary) },
        title = { Text("Đồng bộ dữ liệu database.db") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "Ứng dụng đọc trực tiếp tệp SQLite database.db từ kho GitHub (hoặc nạp từ tệp .db trên máy).",
                    style = MaterialTheme.typography.bodySmall
                )
                OutlinedTextField(
                    value = urlText,
                    onValueChange = { urlText = it },
                    label = { Text("URL tệp database.db trên GitHub") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth().testTag("github_db_url_input")
                )
                OutlinedTextField(
                    value = tokenText,
                    onValueChange = { tokenText = it },
                    label = { Text("GitHub Token (nếu kho Private, tùy chọn)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth()
                )
                if (!lastStatusMsg.isNullOrBlank()) {
                    Surface(
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.6f),
                        shape = RoundedCornerShape(8.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = lastStatusMsg,
                            style = MaterialTheme.typography.bodySmall,
                            modifier = Modifier.padding(8.dp)
                        )
                    }
                }
                OutlinedButton(
                    onClick = onPickLocalDb,
                    enabled = !isSyncing,
                    modifier = Modifier.fillMaxWidth().testTag("pick_local_db_button")
                ) {
                    Icon(Icons.Default.FolderOpen, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Hoặc chọn tệp database.db từ máy")
                }
            }
        },
        confirmButton = {
            Button(
                onClick = { onSyncGithub(urlText, tokenText.ifBlank { null }) },
                enabled = !isSyncing,
                modifier = Modifier.testTag("sync_github_db_confirm")
            ) {
                if (isSyncing) {
                    CircularProgressIndicator(modifier = Modifier.size(16.dp), color = Color.White, strokeWidth = 2.dp)
                    Spacer(Modifier.width(6.dp))
                    Text("Đang tải...")
                } else {
                    Text("Tải từ GitHub")
                }
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Đóng") }
        }
    )
}

@Composable
fun DocumentDetailDialog(
    doc: DocumentEntity,
    onDismiss: () -> Unit,
    onInspectLinks: () -> Unit,
    onPushToTask: () -> Unit,
    onPushToAppraisal: (() -> Unit)? = null,
    onMessage: (String) -> Unit
) {
    val context = LocalContext.current
    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier
                .fillMaxWidth(0.94f)
                .heightIn(max = 680.dp),
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Text(
                        text = doc.so_ky_hieu_vb.ifBlank { "Chi tiết văn bản" },
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.primary
                    )
                    IconButton(onClick = onDismiss, modifier = Modifier.testTag("close_doc_detail")) {
                        Icon(Icons.Default.Close, contentDescription = "Đóng")
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SecurityBadge(doc.do_mat)
                    StatusBadge(if (doc.nguon == "web") doc.trang_thai_vb else doc.trang_thai_xu_ly)
                    if (doc.co_thoi_han == 1) {
                        SemanticBadge("Có thời hạn", SemanticColors.WarningBg, SemanticColors.WarningFg)
                    }
                }
                HorizontalDivider(modifier = Modifier.padding(vertical = 10.dp))
                Column(
                    modifier = Modifier
                        .weight(1f, fill = false)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    DetailRow("Phân loại / Nguồn", "${doc.phan_loai} (${if (doc.nguon == "web") "VBDH Web" else "Nội bộ"})")
                    DetailRow("Loại văn bản", doc.loai_vb)
                    if (doc.so_den.isNotBlank()) DetailRow("Số đến", doc.so_den)
                    if (doc.so_di.isNotBlank()) DetailRow("Số đi", doc.so_di)
                    DetailRow("Đơn vị gửi / Ban hành", doc.don_vi_gui)
                    if (doc.don_vi_thuc_hien.isNotBlank()) DetailRow("Đơn vị thực hiện", doc.don_vi_thuc_hien)
                    DetailRow("Trích yếu", doc.trich_yeu)
                    if (doc.phuong_an_de_xuat.isNotBlank()) DetailRow("Phương án đề xuất", doc.phuong_an_de_xuat)
                    if (doc.ngay_ban_hanh.isNotBlank()) DetailRow("Ngày ban hành", doc.ngay_ban_hanh)
                    if (doc.ngay_nhan_vb.isNotBlank()) DetailRow("Ngày nhận", doc.ngay_nhan_vb)
                    if (doc.ngay_han.isNotBlank()) DetailRow("Hạn xử lý", "${doc.ngay_han} (${doc.han_xu_ly})")
                    if (doc.nguoi_ky.isNotBlank()) DetailRow("Người ký", doc.nguoi_ky)
                    if (doc.y_kien_chi_dao.isNotBlank()) DetailRow("Ý kiến chỉ đạo", doc.y_kien_chi_dao)
                    if (doc.ket_qua.isNotBlank()) DetailRow("Kết quả thực hiện", doc.ket_qua)
                    if (doc.lien_ket.isNotBlank()) DetailRow("Văn bản liên kết", doc.lien_ket)
                    if (doc.accounts.isNotBlank()) DetailRow("Tài khoản VBDH", doc.accounts)
                    if (doc.file_path.isNotBlank()) DetailRow("Tệp đính kèm", doc.file_path)
                }
                HorizontalDivider(modifier = Modifier.padding(vertical = 10.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedButton(
                        onClick = {
                            val cb = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            val summary = "${doc.so_ky_hieu_vb} | ${doc.don_vi_gui} | ${doc.trich_yeu}"
                            cb.setPrimaryClip(ClipData.newPlainText("Văn bản", summary))
                            onMessage("Đã sao chép thông tin văn bản.")
                        },
                        modifier = Modifier.weight(1f).testTag("copy_doc_detail")
                    ) {
                        Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Chép", maxLines = 1)
                    }
                    OutlinedButton(
                        onClick = onInspectLinks,
                        modifier = Modifier.weight(1f).testTag("links_doc_detail")
                    ) {
                        Icon(Icons.Default.Link, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Liên kết", maxLines = 1)
                    }
                }
                Spacer(Modifier.height(6.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        onClick = {
                            onPushToTask()
                            onDismiss()
                        },
                        modifier = Modifier.weight(1f).testTag("push_doc_to_task")
                    ) {
                        Icon(Icons.Default.NotificationsActive, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(4.dp))
                        Text("Nhắc việc", maxLines = 1)
                    }
                    if (onPushToAppraisal != null) {
                        Button(
                            onClick = {
                                onPushToAppraisal()
                                onDismiss()
                            },
                            modifier = Modifier.weight(1f).testTag("push_doc_to_appraisal")
                        ) {
                            Icon(Icons.Default.Gavel, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(4.dp))
                            Text("Thẩm định", maxLines = 1)
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun DetailRow(label: String, value: String) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            text = value.ifBlank { "—" },
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}

@Composable
fun CrossModuleLinksDialog(
    targetCode: String,
    links: List<CrossModuleLink>,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        icon = { Icon(Icons.Default.AccountTree, contentDescription = null) },
        title = { Text("Liên kết đa phân hệ: $targetCode") },
        text = {
            if (links.isEmpty()) {
                Text("Chưa tìm thấy hồ sơ liên quan có chung số hiệu '$targetCode' ở các tab khác.")
            } else {
                LazyColumn(
                    modifier = Modifier.heightIn(max = 360.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(links) { link ->
                        Surface(
                            shape = MaterialTheme.shapes.small,
                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(10.dp)) {
                                Text(
                                    text = link.tabLabel,
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.primary,
                                    fontWeight = FontWeight.Bold
                                )
                                Text(
                                    text = "${link.code} • ${link.date}",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.secondary
                                )
                                Text(
                                    text = link.title,
                                    style = MaterialTheme.typography.bodySmall,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis
                                )
                                if (link.subInfo.isNotBlank()) {
                                    Text(
                                        text = link.subInfo,
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) { Text("Đóng") }
        }
    )
}

@Composable
fun StandardUnitPickerDialog(
    onSelect: (String) -> Unit,
    onDismiss: () -> Unit
) {
    var query by remember { mutableStateOf("") }
    val inSector = remember(query) {
        DocParser.DON_VI_TRONG_NGANH.filter { query.isBlank() || it.contains(query, ignoreCase = true) }
    }
    val outSector = remember(query) {
        DocParser.DON_VI_NGOAI_NGANH.filter { query.isBlank() || it.contains(query, ignoreCase = true) }
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Chọn đơn vị chuẩn") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                CompactSearchField(
                    value = query,
                    onValueChange = { query = it },
                    placeholder = "Tìm phòng, ban, sở, công an...",
                    modifier = Modifier.fillMaxWidth()
                )
                LazyColumn(modifier = Modifier.heightIn(max = 360.dp)) {
                    if (inSector.isNotEmpty()) {
                        item {
                            Text(
                                "Trong ngành Công an",
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier.padding(vertical = 4.dp)
                            )
                        }
                        items(inSector) { unit ->
                            Text(
                                text = unit,
                                style = MaterialTheme.typography.bodyMedium,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable {
                                        onSelect(unit)
                                        onDismiss()
                                    }
                                    .padding(vertical = 10.dp, horizontal = 4.dp)
                            )
                            HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                        }
                    }
                    if (outSector.isNotEmpty()) {
                        item {
                            Text(
                                "Ngoài ngành / Sở, Ban, Ngành",
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.secondary,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier.padding(top = 8.dp, bottom = 4.dp)
                            )
                        }
                        items(outSector) { unit ->
                            Text(
                                text = unit,
                                style = MaterialTheme.typography.bodyMedium,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable {
                                        onSelect(unit)
                                        onDismiss()
                                    }
                                    .padding(vertical = 10.dp, horizontal = 4.dp)
                            )
                            HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) { Text("Đóng") }
        }
    )
}

@Composable
fun DocumentPickerDialog(
    title: String,
    documents: List<DocumentEntity>,
    multiSelect: Boolean,
    initialSelectedCodes: Set<String> = emptySet(),
    onConfirm: (List<DocumentEntity>) -> Unit,
    onDismiss: () -> Unit
) {
    var query by remember { mutableStateOf("") }
    var selectedIds by remember {
        mutableStateOf(
            documents.filter { it.so_ky_hieu_vb in initialSelectedCodes }.map { it.id }.toSet()
        )
    }
    val filtered = remember(documents, query) {
        documents.filter {
            query.isBlank() ||
                it.so_ky_hieu_vb.contains(query, ignoreCase = true) ||
                it.trich_yeu.contains(query, ignoreCase = true) ||
                it.don_vi_gui.contains(query, ignoreCase = true)
        }
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                CompactSearchField(
                    value = query,
                    onValueChange = { query = it },
                    placeholder = "Tìm theo số ký hiệu, trích yếu...",
                    modifier = Modifier.fillMaxWidth()
                )
                LazyColumn(modifier = Modifier.heightIn(max = 340.dp)) {
                    items(filtered, key = { it.id }) { doc ->
                        val isSelected = doc.id in selectedIds
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable {
                                    if (multiSelect) {
                                        selectedIds = if (isSelected) selectedIds - doc.id else selectedIds + doc.id
                                    } else {
                                        onConfirm(listOf(doc))
                                        onDismiss()
                                    }
                                }
                                .padding(vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            if (multiSelect) {
                                Checkbox(
                                    checked = isSelected,
                                    onCheckedChange = { checked ->
                                        selectedIds = if (checked) selectedIds + doc.id else selectedIds - doc.id
                                    }
                                )
                            }
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = "${doc.so_ky_hieu_vb.ifBlank { doc.so_den }} • ${doc.don_vi_gui}",
                                    style = MaterialTheme.typography.labelLarge,
                                    color = MaterialTheme.colorScheme.primary
                                )
                                Text(
                                    text = doc.trich_yeu,
                                    style = MaterialTheme.typography.bodySmall,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                        }
                        HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.2f))
                    }
                }
            }
        },
        confirmButton = {
            if (multiSelect) {
                Button(onClick = {
                    onConfirm(documents.filter { it.id in selectedIds })
                    onDismiss()
                }) {
                    Text("Chọn (${selectedIds.size})")
                }
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Đóng") }
        }
    )
}
