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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Gavel
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.NotificationsActive
import androidx.compose.material.icons.filled.Schedule
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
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
import com.example.R
import com.example.data.local.DocumentEntity
import com.example.ui.MainUiState
import com.example.ui.MainViewModel
import com.example.ui.WebFilterState
import com.example.ui.components.CompactActionPill
import com.example.ui.components.CompactPillChip
import com.example.ui.components.CompactSearchField
import com.example.ui.components.DocumentDetailDialog
import com.example.ui.components.SecurityBadge
import com.example.ui.components.SemanticBadge
import com.example.ui.components.StatusBadge
import com.example.ui.theme.SemanticColors

@Composable
fun WebDocsScreen(
    uiState: MainUiState,
    viewModel: MainViewModel
) {
    val filter = uiState.webFilter
    val docs = uiState.webDocs
    var inspectingDoc by remember { mutableStateOf<DocumentEntity?>(null) }

    val accountsList = remember(docs) {
        docs.map { it.accounts }.filter { it.isNotBlank() }.distinct().sorted()
    }
    val unitsList = remember(docs) {
        docs.map { it.don_vi_gui }.filter { it.isNotBlank() }.distinct().sorted()
    }

    val matCounts = remember(docs) {
        mapOf(
            "Tất cả" to docs.size,
            "Tuyệt mật" to docs.count { it.do_mat.contains("A", ignoreCase = true) || it.do_mat.contains("Tuyệt mật", ignoreCase = true) },
            "Tối mật" to docs.count { it.do_mat.contains("B", ignoreCase = true) || it.do_mat.contains("Tối mật", ignoreCase = true) },
            "Mật" to docs.count { it.do_mat.contains("C", ignoreCase = true) || (it.do_mat.contains("Mật", ignoreCase = true) && !it.do_mat.contains("Không", ignoreCase = true) && !it.do_mat.contains("Tối", ignoreCase = true) && !it.do_mat.contains("Tuyệt", ignoreCase = true)) },
            "Không mật" to docs.count { it.do_mat.isBlank() || it.do_mat.contains("Không mật", ignoreCase = true) }
        )
    }

    val statusCounts = remember(docs) {
        mapOf(
            "Tất cả" to docs.size,
            "Đang xử lý" to docs.count { it.trang_thai_vb.contains("Đang xử lý", ignoreCase = true) },
            "Hoàn thành" to docs.count { it.trang_thai_vb.contains("Hoàn thành", ignoreCase = true) },
            "Có hạn" to docs.count { it.co_thoi_han == 1 }
        )
    }

    val filtered = remember(docs, filter) {
        docs.filter { d ->
            val matchKw = filter.keyword.isBlank() ||
                d.trich_yeu.contains(filter.keyword, ignoreCase = true) ||
                d.so_ky_hieu_vb.contains(filter.keyword, ignoreCase = true) ||
                d.so_den.contains(filter.keyword, ignoreCase = true) ||
                d.don_vi_gui.contains(filter.keyword, ignoreCase = true) ||
                d.phuong_an_de_xuat.contains(filter.keyword, ignoreCase = true)
            val matchAcc = filter.account.isBlank() || d.accounts == filter.account
            val matchDv = filter.donVi.isBlank() || d.don_vi_gui == filter.donVi
            val matchMat = when (filter.doMat) {
                "Tất cả" -> true
                "Tuyệt mật" -> d.do_mat.contains("A", ignoreCase = true) || d.do_mat.contains("Tuyệt", ignoreCase = true)
                "Tối mật" -> d.do_mat.contains("B", ignoreCase = true) || d.do_mat.contains("Tối", ignoreCase = true)
                "Mật" -> d.do_mat.contains("C", ignoreCase = true) || (d.do_mat.contains("Mật", ignoreCase = true) && !d.do_mat.contains("Không", ignoreCase = true) && !d.do_mat.contains("Tối", ignoreCase = true))
                else -> d.do_mat.isBlank() || d.do_mat.contains("Không mật", ignoreCase = true)
            }
            val matchStatus = when (filter.trangThai) {
                "Tất cả" -> true
                "Có hạn" -> d.co_thoi_han == 1
                else -> d.trang_thai_vb.contains(filter.trangThai, ignoreCase = true)
            }
            matchKw && matchAcc && matchDv && matchMat && matchStatus
        }
    }

    if (inspectingDoc != null) {
        val doc = inspectingDoc!!
        DocumentDetailDialog(
            doc = doc,
            onDismiss = { inspectingDoc = null },
            onInspectLinks = { viewModel.inspectCrossLinks(doc.so_ky_hieu_vb, "web", doc.id) },
            onPushToTask = { viewModel.pushDocToTask(doc) },
            onPushToAppraisal = { viewModel.pushDocToAppraisal(doc) },
            onMessage = { viewModel.showMessage(it) }
        )
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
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
                    onValueChange = { kw -> viewModel.updateWebFilter { it.copy(keyword = kw) } },
                    placeholder = "Tìm trích yếu, SKH, số đến, đơn vị...",
                    modifier = Modifier.weight(1f).testTag("web_search_input")
                )
                Surface(
                    shape = RoundedCornerShape(9.dp),
                    color = MaterialTheme.colorScheme.secondaryContainer,
                    modifier = Modifier
                        .height(38.dp)
                        .clickable { viewModel.exportDocumentsCsv(filtered, "Van_Ban_VBDH") }
                        .testTag("web_export_csv_button")
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 10.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Icon(Icons.Default.Download, contentDescription = "Xuất CSV", modifier = Modifier.size(15.dp))
                        Text("CSV (${filtered.size})", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                    }
                }
            }

            Spacer(Modifier.height(5.dp))

            // Row 1 filters: Account, Unit, Status
            Row(
                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(5.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                var accExpanded by remember { mutableStateOf(false) }
                Box {
                    CompactPillChip(
                        label = filter.account.ifBlank { "TK: Tất cả" },
                        selected = filter.account.isNotBlank(),
                        onClick = { accExpanded = true }
                    )
                    DropdownMenu(expanded = accExpanded, onDismissRequest = { accExpanded = false }) {
                        DropdownMenuItem(
                            text = { Text("Tất cả tài khoản") },
                            onClick = {
                                viewModel.updateWebFilter { it.copy(account = "") }
                                accExpanded = false
                            }
                        )
                        accountsList.forEach { acc ->
                            DropdownMenuItem(
                                text = { Text(acc) },
                                onClick = {
                                    viewModel.updateWebFilter { it.copy(account = acc) }
                                    accExpanded = false
                                }
                            )
                        }
                    }
                }

                var unitExpanded by remember { mutableStateOf(false) }
                Box {
                    CompactPillChip(
                        label = filter.donVi.ifBlank { "Đơn vị: Tất cả" },
                        selected = filter.donVi.isNotBlank(),
                        onClick = { unitExpanded = true }
                    )
                    DropdownMenu(expanded = unitExpanded, onDismissRequest = { unitExpanded = false }) {
                        DropdownMenuItem(
                            text = { Text("Tất cả đơn vị") },
                            onClick = {
                                viewModel.updateWebFilter { it.copy(donVi = "") }
                                unitExpanded = false
                            }
                        )
                        unitsList.forEach { u ->
                            DropdownMenuItem(
                                text = { Text(u) },
                                onClick = {
                                    viewModel.updateWebFilter { it.copy(donVi = u) }
                                    unitExpanded = false
                                }
                            )
                        }
                    }
                }

                listOf("Tất cả", "Đang xử lý", "Hoàn thành", "Có hạn").forEach { key ->
                    val count = statusCounts[key] ?: 0
                    CompactPillChip(
                        label = "$key ($count)",
                        selected = filter.trangThai == key,
                        onClick = { viewModel.updateWebFilter { it.copy(trangThai = key) } }
                    )
                }
            }

            Spacer(Modifier.height(4.dp))

            // Row 2 filters: Độ mật + Xóa lọc
            Row(
                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(5.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                listOf("Tất cả", "Tuyệt mật", "Tối mật", "Mật", "Không mật").forEach { key ->
                    val count = matCounts[key] ?: 0
                    CompactPillChip(
                        label = "$key ($count)",
                        selected = filter.doMat == key,
                        onClick = { viewModel.updateWebFilter { it.copy(doMat = key) } },
                        accentColor = MaterialTheme.colorScheme.secondary
                    )
                }
                if (filter != WebFilterState()) {
                    CompactPillChip(
                        label = "Xóa lọc",
                        selected = false,
                        onClick = { viewModel.updateWebFilter { WebFilterState() } },
                        accentColor = MaterialTheme.colorScheme.error
                    )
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
                    contentPadding = PaddingValues(bottom = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    items(filtered, key = { it.id }) { doc ->
                        WebDocCard(
                            doc = doc,
                            onClick = { inspectingDoc = doc },
                            onToggleDeadline = { viewModel.toggleDocumentDeadline(doc.id) },
                            onPushToTask = { viewModel.pushDocToTask(doc) },
                            onPushToAppraisal = { viewModel.pushDocToAppraisal(doc) },
                            onInspectLinks = { viewModel.inspectCrossLinks(doc.so_ky_hieu_vb, "web", doc.id) }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun WebDocCard(
    doc: DocumentEntity,
    onClick: () -> Unit,
    onToggleDeadline: () -> Unit,
    onPushToTask: () -> Unit,
    onPushToAppraisal: () -> Unit,
    onInspectLinks: () -> Unit
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .testTag("web_doc_card_${doc.id}"),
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
                Row(
                    horizontalArrangement = Arrangement.spacedBy(5.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.weight(1f)
                ) {
                    if (doc.so_den.isNotBlank()) {
                        SemanticBadge("Đến ${doc.so_den}", MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.onPrimaryContainer)
                    }
                    Text(
                        text = doc.so_ky_hieu_vb.ifBlank { "Chưa có SKH" },
                        style = MaterialTheme.typography.labelLarge.copy(fontSize = 12.5.sp),
                        color = MaterialTheme.colorScheme.primary,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    if (doc.loai_vb.isNotBlank()) {
                        Text(
                            text = "• ${doc.loai_vb}",
                            style = MaterialTheme.typography.labelSmall.copy(fontSize = 10.5.sp),
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1
                        )
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    SecurityBadge(doc.do_mat)
                    StatusBadge(doc.trang_thai_vb)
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
                    append(doc.don_vi_gui.ifBlank { "Chưa rõ ĐV gửi" })
                    if (doc.don_vi_thuc_hien.isNotBlank()) append(" → ${doc.don_vi_thuc_hien}")
                    if (doc.ngay_nhan_vb.isNotBlank()) append(" • Nhận: ${doc.ngay_nhan_vb}")
                    if (doc.accounts.isNotBlank()) append(" • TK: ${doc.accounts}")
                },
                style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.sp),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )

            if (doc.phuong_an_de_xuat.isNotBlank()) {
                Text(
                    text = "Đề xuất: ${doc.phuong_an_de_xuat}",
                    style = MaterialTheme.typography.bodySmall.copy(fontSize = 11.5.sp),
                    color = MaterialTheme.colorScheme.secondary,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(5.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                if (doc.co_thoi_han == 1) {
                    SemanticBadge("Có hạn", SemanticColors.WarningBg, SemanticColors.WarningFg)
                }
                CompactActionPill(
                    label = if (doc.co_thoi_han == 1) "Bỏ hạn" else "Có hạn",
                    icon = Icons.Default.Schedule,
                    tint = SemanticColors.WarningFg,
                    onClick = onToggleDeadline
                )
                CompactActionPill(
                    label = "Nhắc việc",
                    icon = Icons.Default.NotificationsActive,
                    tint = MaterialTheme.colorScheme.primary,
                    onClick = onPushToTask
                )
                CompactActionPill(
                    label = "Thẩm định",
                    icon = Icons.Default.Gavel,
                    tint = MaterialTheme.colorScheme.secondary,
                    onClick = onPushToAppraisal
                )
                CompactActionPill(
                    label = "Liên kết",
                    icon = Icons.Default.Link,
                    tint = SemanticColors.InfoFg,
                    onClick = onInspectLinks
                )
            }
        }
    }
}
