package com.example.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.AttachFile
import androidx.compose.material.icons.filled.CenterFocusStrong
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.ZoomIn
import androidx.compose.material.icons.filled.ZoomOut
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.data.local.LegalDocumentEntity
import com.example.data.local.LegalFileEntity
import com.example.data.local.LegalUnitEntity
import com.example.domain.parser.MindmapArticleNode
import com.example.domain.parser.MindmapSvgGenerator
import com.example.ui.components.SemanticBadge
import com.example.ui.components.StatusBadge
import com.example.ui.theme.SemanticColors

@Composable
fun QpplDetailScreen(
    doc: LegalDocumentEntity,
    units: List<LegalUnitEntity>,
    files: List<LegalFileEntity>,
    onBack: () -> Unit,
    onExportSvg: () -> Unit,
    onInspectLinks: () -> Unit
) {
    var detailTab by remember { mutableIntStateOf(0) }
    val tabTitles = listOf("Toàn văn", "Cấu trúc", "Mindmap", "Tệp (${files.size})")

    Column(modifier = Modifier.fillMaxSize()) {
        Surface(
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 2.dp,
            modifier = Modifier.fillMaxWidth()
        ) {
            Column(modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
                        IconButton(onClick = onBack, modifier = Modifier.testTag("qppl_detail_back")) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Quay lại")
                        }
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "${doc.doc_type} ${doc.code}",
                                style = MaterialTheme.typography.titleMedium,
                                color = MaterialTheme.colorScheme.primary,
                                fontWeight = FontWeight.Bold
                            )
                            Text(
                                text = doc.title,
                                style = MaterialTheme.typography.bodySmall,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                    IconButton(onClick = onInspectLinks) {
                        Icon(Icons.Default.Link, contentDescription = "Liên kết chéo")
                    }
                }
                Spacer(Modifier.height(6.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    StatusBadge(doc.status)
                    if (doc.issuer.isNotBlank()) SemanticBadge(doc.issuer, SemanticColors.NeutralBg, SemanticColors.NeutralFg)
                    if (doc.effective_date.isNotBlank()) SemanticBadge("HL: ${doc.effective_date}", SemanticColors.InfoBg, SemanticColors.InfoFg)
                }
            }
        }

        TabRow(selectedTabIndex = detailTab) {
            tabTitles.forEachIndexed { idx, label ->
                Tab(
                    selected = detailTab == idx,
                    onClick = { detailTab = idx },
                    text = { Text(label, maxLines = 1) },
                    modifier = Modifier.testTag("qppl_detail_tab_$idx")
                )
            }
        }

        when (detailTab) {
            0 -> DecreeReaderView(doc, units)
            1 -> StructureTreeView(units)
            2 -> InteractiveMindmapView(doc, units, onExportSvg)
            3 -> AttachedFilesView(files)
        }
    }
}

@Composable
private fun DecreeReaderView(doc: LegalDocumentEntity, units: List<LegalUnitEntity>) {
    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(horizontal = 16.dp),
        contentPadding = PaddingValues(vertical = 16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        item {
            Column(
                modifier = Modifier.fillMaxWidth().padding(bottom = 12.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = doc.issuer.uppercase().ifBlank { "CƠ QUAN BAN HÀNH" },
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.Bold,
                    textAlign = TextAlign.Center
                )
                Text(
                    text = "${doc.doc_type.uppercase()} SỐ ${doc.code}",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                    fontWeight = FontWeight.Bold,
                    textAlign = TextAlign.Center
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    text = doc.title,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                    textAlign = TextAlign.Center
                )
                HorizontalDivider(modifier = Modifier.padding(top = 12.dp))
            }
        }

        if (units.isEmpty() && doc.full_text.isNotBlank()) {
            item {
                Text(doc.full_text, style = MaterialTheme.typography.bodyMedium)
            }
        } else {
            items(units, key = { it.id }) { u ->
                when (u.unit_type) {
                    "part", "chapter" -> {
                        Text(
                            text = "${u.unit_number.uppercase()}\n${u.unit_title.uppercase()}",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.primary,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 4.dp)
                        )
                    }
                    "section" -> {
                        Text(
                            text = "${u.unit_number}: ${u.unit_title}",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.secondary,
                            modifier = Modifier.padding(top = 8.dp)
                        )
                    }
                    "article" -> {
                        val header = if (u.unit_title.isNotBlank()) "${u.unit_number}. ${u.unit_title}" else u.unit_number
                        Text(
                            text = header,
                            style = MaterialTheme.typography.bodyLarge,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.padding(top = 8.dp)
                        )
                        val bodyWithoutFirstLine = u.content.substringAfter('\n', "")
                        if (bodyWithoutFirstLine.isNotBlank() && bodyWithoutFirstLine != u.content) {
                            Text(text = bodyWithoutFirstLine, style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                    "clause" -> {
                        Text(
                            text = u.content,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(start = 12.dp)
                        )
                    }
                    "point" -> {
                        Text(
                            text = u.content,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(start = 24.dp)
                        )
                    }
                    else -> {
                        Text(
                            text = u.content,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun StructureTreeView(units: List<LegalUnitEntity>) {
    var inspectingUnit by remember { mutableStateOf<LegalUnitEntity?>(null) }

    if (inspectingUnit != null) {
        val u = inspectingUnit!!
        AlertDialog(
            onDismissRequest = { inspectingUnit = null },
            title = { Text(u.full_path.ifBlank { u.unit_number }) },
            text = {
                Text(
                    text = u.content,
                    style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.verticalScroll(rememberScrollState())
                )
            },
            confirmButton = { TextButton(onClick = { inspectingUnit = null }) { Text("Đóng") } }
        )
    }

    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(horizontal = 12.dp),
        contentPadding = PaddingValues(vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp)
    ) {
        val structural = units.filter { it.unit_type in listOf("part", "chapter", "section", "article") }
        items(structural, key = { it.id }) { u ->
            val indent = when (u.unit_type) {
                "part" -> 0.dp
                "chapter" -> 8.dp
                "section" -> 18.dp
                else -> 28.dp
            }
            Surface(
                shape = MaterialTheme.shapes.small,
                color = if (u.unit_type == "chapter" || u.unit_type == "part")
                    MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.45f)
                else MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.3f)),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(start = indent)
                    .clickable { inspectingUnit = u }
            ) {
                Column(modifier = Modifier.padding(10.dp)) {
                    Text(
                        text = "${u.unit_number}${if (u.unit_title.isNotBlank()) " — ${u.unit_title}" else ""}",
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = if (u.unit_type == "article") FontWeight.Medium else FontWeight.Bold,
                        color = if (u.unit_type == "article") MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.primary
                    )
                }
            }
        }
    }
}

@Composable
private fun InteractiveMindmapView(
    doc: LegalDocumentEntity,
    units: List<LegalUnitEntity>,
    onExportSvg: () -> Unit
) {
    val tree = remember(doc, units) { MindmapSvgGenerator.buildTree(units, doc) }
    val textMeasurer = rememberTextMeasurer()

    var scale by remember { mutableFloatStateOf(0.85f) }
    var offset by remember { mutableStateOf(Offset(40f, 80f)) }
    var selectedArticle by remember { mutableStateOf<MindmapArticleNode?>(null) }

    if (selectedArticle != null) {
        val art = selectedArticle!!
        AlertDialog(
            onDismissRequest = { selectedArticle = null },
            title = { Text("${art.number}: ${art.title}") },
            text = {
                Column(modifier = Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (art.clauseCount > 0) {
                        SemanticBadge("${art.clauseCount} khoản", SemanticColors.InfoBg, SemanticColors.InfoFg)
                    }
                    Text(art.fullContent, style = MaterialTheme.typography.bodyMedium)
                }
            },
            confirmButton = { TextButton(onClick = { selectedArticle = null }) { Text("Đóng") } }
        )
    }

    // Pre-compute virtual layout coordinates (independent of canvas size) for nodes & hit-testing
    data class LayoutArticle(val node: MindmapArticleNode, val rect: Rect, val colorLong: Long, val textColorLong: Long)
    data class LayoutChapter(val title: String, val number: String, val rect: Rect, val strokeLong: Long, val bgLong: Long, val textLong: Long, val articles: List<LayoutArticle>)

    val layout = remember(tree) {
        val rootW = 280f; val rootH = 88f
        val chapW = 270f; val chapH = 64f
        val artW = 320f; val artH = 54f
        val xRoot = 40f
        val xChap = xRoot + rootW + 90f
        val xArt = xChap + chapW + 90f
        val rowGap = 16f

        var curY = 40f
        val chapLayouts = mutableListOf<LayoutChapter>()
        for (chap in tree.chapters) {
            val startY = curY
            val artLayouts = mutableListOf<LayoutArticle>()
            if (chap.articles.isEmpty()) {
                curY += chapH + rowGap
            } else {
                for (art in chap.articles) {
                    val r = Rect(xArt, curY, xArt + artW, curY + artH)
                    artLayouts.add(LayoutArticle(art, r, chap.color.strokeColorLong, chap.color.textColorLong))
                    curY += artH + rowGap
                }
            }
            val endY = curY - rowGap
            val chapY = (startY + endY) / 2f - chapH / 2f
            chapLayouts.add(
                LayoutChapter(
                    title = chap.title,
                    number = chap.number,
                    rect = Rect(xChap, chapY, xChap + chapW, chapY + chapH),
                    strokeLong = chap.color.strokeColorLong,
                    bgLong = chap.color.bgColorLong,
                    textLong = chap.color.textColorLong,
                    articles = artLayouts
                )
            )
        }
        val totalH = maxOf(curY + 40f, 360f)
        val yRoot = totalH / 2f - rootH / 2f
        val rootRect = Rect(xRoot, yRoot, xRoot + rootW, yRoot + rootH)
        rootRect to chapLayouts
    }

    Box(modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        if (tree.chapters.isEmpty()) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text("Chưa có cấu trúc Chương/Điều để vẽ Mindmap.")
            }
        } else {
            Canvas(
                modifier = Modifier
                    .fillMaxSize()
                    .pointerInput(Unit) {
                        detectTransformGestures { _, pan, zoom, _ ->
                            scale = (scale * zoom).coerceIn(0.35f, 2.5f)
                            offset += pan
                        }
                    }
                    .pointerInput(layout) {
                        detectTapGestures { tapOffset ->
                            val worldX = (tapOffset.x - offset.x) / scale
                            val worldY = (tapOffset.y - offset.y) / scale
                            val hit = layout.second
                                .flatMap { it.articles }
                                .firstOrNull { it.rect.contains(Offset(worldX, worldY)) }
                            if (hit != null) {
                                selectedArticle = hit.node
                            }
                        }
                    }
                    .testTag("mindmap_canvas")
            ) {
                val (rootRect, chaps) = layout
                withTransform({
                    translate(offset.x, offset.y)
                    scale(scale, scale, pivot = Offset.Zero)
                }) {
                    // Draw connectors and Chapter/Article nodes
                    val rootRight = Offset(rootRect.right, rootRect.center.y)
                    for (chap in chaps) {
                        val chapLeft = Offset(chap.rect.left, chap.rect.center.y)
                        val chapRight = Offset(chap.rect.right, chap.rect.center.y)
                        val chapStroke = Color(chap.strokeLong)

                        val rootToChap = Path().apply {
                            moveTo(rootRight.x, rootRight.y)
                            val cx1 = rootRight.x + (chapLeft.x - rootRight.x) * 0.55f
                            val cx2 = rootRight.x + (chapLeft.x - rootRight.x) * 0.45f
                            cubicTo(cx1, rootRight.y, cx2, chapLeft.y, chapLeft.x, chapLeft.y)
                        }
                        drawPath(rootToChap, color = chapStroke.copy(alpha = 0.7f), style = Stroke(width = 4f))

                        for (art in chap.articles) {
                            val artLeft = Offset(art.rect.left, art.rect.center.y)
                            val chapToArt = Path().apply {
                                moveTo(chapRight.x, chapRight.y)
                                val cx1 = chapRight.x + (artLeft.x - chapRight.x) * 0.55f
                                val cx2 = chapRight.x + (artLeft.x - chapRight.x) * 0.45f
                                cubicTo(cx1, chapRight.y, cx2, artLeft.y, artLeft.x, artLeft.y)
                            }
                            drawPath(chapToArt, color = chapStroke.copy(alpha = 0.55f), style = Stroke(width = 2.5f))

                            // Article node
                            drawRoundRect(
                                color = Color.White,
                                topLeft = art.rect.topLeft,
                                size = art.rect.size,
                                cornerRadius = CornerRadius(12f, 12f)
                            )
                            drawRoundRect(
                                color = chapStroke,
                                topLeft = art.rect.topLeft,
                                size = art.rect.size,
                                cornerRadius = CornerRadius(12f, 12f),
                                style = Stroke(width = 2f)
                            )
                            drawRoundRect(
                                color = chapStroke,
                                topLeft = art.rect.topLeft,
                                size = Size(8f, art.rect.height),
                                cornerRadius = CornerRadius(4f, 4f)
                            )
                            val artText = "${art.node.number}: ${art.node.title}".take(34)
                            val measuredArt = textMeasurer.measure(
                                text = artText,
                                style = TextStyle(color = Color(art.textColorLong), fontSize = 12.sp, fontWeight = FontWeight.SemiBold),
                                constraints = Constraints(maxWidth = (art.rect.width - 28f).toInt()),
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            drawText(measuredArt, topLeft = Offset(art.rect.left + 16f, art.rect.top + 10f))
                            val subMeasured = textMeasurer.measure(
                                text = if (art.node.clauseCount > 0) "${art.node.clauseCount} khoản • Chạm để đọc" else "Chạm để đọc chi tiết",
                                style = TextStyle(color = Color(0xFF64748B), fontSize = 10.sp)
                            )
                            drawText(subMeasured, topLeft = Offset(art.rect.left + 16f, art.rect.top + 32f))
                        }

                        // Chapter node
                        drawRoundRect(
                            color = Color(chap.bgLong),
                            topLeft = chap.rect.topLeft,
                            size = chap.rect.size,
                            cornerRadius = CornerRadius(14f, 14f)
                        )
                        drawRoundRect(
                            color = chapStroke,
                            topLeft = chap.rect.topLeft,
                            size = chap.rect.size,
                            cornerRadius = CornerRadius(14f, 14f),
                            style = Stroke(width = 3f)
                        )
                        val chapNumM = textMeasurer.measure(
                            text = chap.number,
                            style = TextStyle(color = Color(chap.textLong), fontSize = 12.sp, fontWeight = FontWeight.Bold)
                        )
                        drawText(chapNumM, topLeft = Offset(chap.rect.left + 14f, chap.rect.top + 10f))
                        val chapTitleM = textMeasurer.measure(
                            text = chap.title.take(30),
                            style = TextStyle(color = Color(chap.textLong), fontSize = 11.sp),
                            constraints = Constraints(maxWidth = (chap.rect.width - 28f).toInt()),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        drawText(chapTitleM, topLeft = Offset(chap.rect.left + 14f, chap.rect.top + 32f))
                    }

                    // Root node
                    drawRoundRect(
                        color = Color(0xFF134E2C),
                        topLeft = rootRect.topLeft,
                        size = rootRect.size,
                        cornerRadius = CornerRadius(18f, 18f)
                    )
                    val rootTopM = textMeasurer.measure(
                        text = "${tree.docType.uppercase()} • ${tree.code}",
                        style = TextStyle(color = Color(0xFF93C5FD), fontSize = 11.sp, fontWeight = FontWeight.Bold)
                    )
                    drawText(rootTopM, topLeft = Offset(rootRect.left + 16f, rootRect.top + 14f))
                    val rootTitleM = textMeasurer.measure(
                        text = tree.title.take(52),
                        style = TextStyle(color = Color.White, fontSize = 12.sp, fontWeight = FontWeight.SemiBold),
                        constraints = Constraints(maxWidth = (rootRect.width - 32f).toInt()),
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                    drawText(rootTitleM, topLeft = Offset(rootRect.left + 16f, rootRect.top + 36f))
                }
            }
        }

        // Overlay zoom + export controls
        Surface(
            shape = MaterialTheme.shapes.medium,
            tonalElevation = 4.dp,
            modifier = Modifier.align(Alignment.BottomEnd).padding(12.dp)
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.padding(horizontal = 6.dp, vertical = 4.dp)
            ) {
                IconButton(onClick = { scale = (scale - 0.15f).coerceAtLeast(0.35f) }) {
                    Icon(Icons.Default.ZoomOut, contentDescription = "Thu nhỏ")
                }
                IconButton(onClick = { scale = 0.85f; offset = Offset(40f, 80f) }) {
                    Icon(Icons.Default.CenterFocusStrong, contentDescription = "Đặt lại góc nhìn")
                }
                IconButton(onClick = { scale = (scale + 0.15f).coerceAtMost(2.5f) }) {
                    Icon(Icons.Default.ZoomIn, contentDescription = "Phóng to")
                }
                Spacer(Modifier.width(4.dp))
                OutlinedButton(onClick = onExportSvg, modifier = Modifier.testTag("export_mindmap_svg_button")) {
                    Icon(Icons.Default.Download, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("SVG")
                }
            }
        }
    }
}

@Composable
private fun AttachedFilesView(files: List<LegalFileEntity>) {
    if (files.isEmpty()) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Text(
                "Văn bản này chưa có tệp đính kèm riêng (được lưu dạng toàn văn bóc tách).",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(24.dp),
                textAlign = TextAlign.Center
            )
        }
    } else {
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(files, key = { it.id }) { f ->
                Surface(
                    shape = MaterialTheme.shapes.medium,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f)),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Default.AttachFile, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                        Spacer(Modifier.width(10.dp))
                        Column(modifier = Modifier.weight(1f)) {
                            Text(f.original_filename, style = MaterialTheme.typography.titleSmall)
                            Text("${f.file_type.uppercase()} • ${f.file_size} bytes • ${f.uploaded_at}", style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
        }
    }
}
