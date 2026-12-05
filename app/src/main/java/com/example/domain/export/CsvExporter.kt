package com.example.domain.export

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import com.example.data.local.AppraisalEntity
import com.example.data.local.DocumentEntity
import com.example.data.local.TaskDirectiveEntity
import com.example.domain.parser.TaskStatusEngine
import java.io.File

object CsvExporter {

    private fun csvCell(raw: String?): String {
        val cleaned = (raw ?: "").replace("\"", "\"\"")
        return "\"$cleaned\""
    }

    fun exportDocumentsCsv(context: Context, docs: List<DocumentEntity>, filePrefix: String): File {
        val header = listOf(
            "TT", "Phân loại", "Loại VB", "Số đến", "Số ký hiệu", "Độ mật",
            "Cơ quan / Đơn vị gửi", "Đơn vị thực hiện", "Ngày ban hành", "Ngày nhận",
            "Trích yếu", "Phương án đề xuất", "Trạng thái", "Tài khoản", "Có hạn"
        ).joinToString(",") { csvCell(it) }

        val rows = docs.mapIndexed { idx, d ->
            listOf(
                (idx + 1).toString(),
                d.phan_loai,
                d.loai_vb,
                d.so_den,
                d.so_ky_hieu_vb,
                d.do_mat,
                d.don_vi_gui,
                d.don_vi_thuc_hien,
                d.ngay_ban_hanh,
                d.ngay_nhan_vb,
                d.trich_yeu,
                d.phuong_an_de_xuat,
                if (d.nguon == "web") d.trang_thai_vb else d.trang_thai_xu_ly,
                d.accounts,
                if (d.co_thoi_han == 1) "Có hạn" else "Không"
            ).joinToString(",") { csvCell(it) }
        }
        return writeExportFile(context, "${filePrefix}.csv", "\uFEFF" + header + "\n" + rows.joinToString("\n"))
    }

    fun exportTasksCsv(context: Context, tasks: List<TaskDirectiveEntity>): File {
        val header = listOf(
            "STT", "Nội dung chỉ đạo", "Văn bản chỉ đạo", "Đơn vị được giao",
            "Thời hạn", "Chu kỳ", "Tiến độ", "Văn bản triển khai", "Trạng thái thực tế", "Ghi chú"
        ).joinToString(",") { csvCell(it) }

        val rows = tasks.mapIndexed { idx, t ->
            val st = TaskStatusEngine.computeStatus(t.thoi_han, t.tien_do, t.chu_ky)
            listOf(
                (idx + 1).toString(),
                t.noi_dung_chi_dao,
                t.van_ban_chi_dao,
                t.don_vi_duoc_giao,
                st.hanHienThi,
                t.chu_ky,
                t.tien_do,
                t.vb_thuc_hien,
                st.trangThai,
                t.ghi_chu
            ).joinToString(",") { csvCell(it) }
        }
        return writeExportFile(context, "Bang_Theo_Doi_Chi_Dao.csv", "\uFEFF" + header + "\n" + rows.joinToString("\n"))
    }

    fun exportAppraisalsCsv(context: Context, items: List<AppraisalEntity>): File {
        val header = listOf(
            "STT", "Số đề nghị", "Tên văn bản / Dự thảo", "Đơn vị gửi",
            "Người xử lý", "VB nguồn", "Ngày gửi", "Số lần", "Trạng thái",
            "Hạn thẩm định", "Số VB chính thức", "Ngày ban hành", "Ý kiến thẩm định"
        ).joinToString(",") { csvCell(it) }

        val rows = items.mapIndexed { idx, a ->
            listOf(
                (idx + 1).toString(),
                a.ma_ho_so,
                a.ten_van_ban,
                a.don_vi_gui,
                a.chuyen_vien_thu_ly,
                a.so_ky_hieu_nguon,
                a.ngay_gui_lan_dau,
                a.so_lan_tham_dinh.toString(),
                a.trang_thai,
                a.han_tham_dinh,
                a.so_van_ban_chinh_thuc,
                a.ngay_ban_hanh_chinh_thuc,
                a.y_kien_tham_dinh
            ).joinToString(",") { csvCell(it) }
        }
        return writeExportFile(context, "Ho_So_Tham_Dinh.csv", "\uFEFF" + header + "\n" + rows.joinToString("\n"))
    }

    fun exportSvgFile(context: Context, fileName: String, svgContent: String): File {
        return writeExportFile(context, fileName, svgContent)
    }

    private fun writeExportFile(context: Context, fileName: String, content: String): File {
        val dir = File(context.cacheDir, "exports").apply { mkdirs() }
        val file = File(dir, fileName)
        file.writeText(content, Charsets.UTF_8)
        return file
    }

    fun shareFile(context: Context, file: File, mimeType: String) {
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = mimeType
            putExtra(Intent.EXTRA_STREAM, uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        context.startActivity(Intent.createChooser(intent, "Chia sẻ / Xuất tệp: ${file.name}"))
    }
}
