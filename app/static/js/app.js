/**
 * QUẢN LÝ VÀ THEO DÕI VĂN BẢN - LÊ MINH HOÀNG
 * Controller JavaScript Giao diện Web - 100% Offline
 * Đồng bộ chuẩn xác 1:1 cả GIAO DIỆN và NỘI DUNG với Bản Desktop App (Tkinter/TTK):
 *   - 5 Tab ngang trên cùng (Header 36px + Nav 30px, KHÔNG có Sidebar trái)
 *   - Tab 1: Tra cứu Văn bản Web (VBDH BCA) - Tách biệt chỉ xem & tra cứu Web, Context Menu chuột phải
 *   - Tab 2: Đồng bộ & Quét VBDH - Checkbox tài khoản, Lập lịch định kỳ, Live Console
 *   - Tab 3: Quản lý VB File (Nội bộ) - Form 2 dòng v4 (12 ô), Đa chọn xóa hàng loạt
 *   - Tab 4: Theo dõi Nhắc việc - Cập nhật tiến độ & chỉ đạo, Bảng phân màu, Thống kê tiến độ dưới đáy
 *   - Tab 5: Quét Thư mục File - Quét regex thông minh, Danh sách chờ phân loại
 */

const state = {
  activeTab: 'tab-file',

  // Tab 1: Tra cứu Web VBDH
  web: {
    documents: [],
    selectedDoc: null,
    query: '',
    doMat: 'Tất cả độ mật',
    status: 'Tất cả trạng thái',
    account: '',
    donVi: '',
    coThoiHanOnly: false
  },

  // Tab 2: Đồng bộ & Quét VBDH
  sync: {
    isRunning: false,
    interval: null
  },

  // Tab 2: Quản lý VB File (Nội bộ)
  file: {
    documents: [],
    selectedDoc: null,
    checkedIds: new Set()
  },

  // Tab 3: Thẩm định văn bản (Dự thảo các phòng nghiệp vụ)
  thamDinh: {
    documents: [],
    selectedDoc: null,
    keyword: '',
    donVi: '',
    trangThai: '',
    soLan: '',
    pickDocs: [],
    selectedPickDoc: null
  },

  // Tab 4: Theo dõi Nhắc việc
  tasks: {
    documents: [],
    selectedDoc: null
  },

  // Tab 5: Quét Thư mục File
  scanner: {
    folders: [],
    selectedFolderId: null,
    pendingDocs: [],
    checkedPendingIds: new Set()
  },

  // Modal Liên kết văn bản
  linkDocs: {
    target: null, // 'file' hoặc 'task_sp'
    documents: [],
    selectedIds: new Set()
  },

  // Tab 4: Cài đặt (2 mục con: Quét file & Đồng bộ VBDH)
  settings: {
    activeSubtab: 'scanner'
  },
  currentUser: null
};

// =========================================================================
// KHỞI ĐỘNG HỆ THỐNG KHI DOM SẴN SÀNG
// =========================================================================
document.addEventListener('DOMContentLoaded', () => {
  initTopNavigation();
  initSettingsSubtabs();
  initTab1Web();
  initTab2Sync();
  initTab3File();
  initTabThamDinh();
  initTab4Tasks();
  initTab5Scanner();
  initModals();
  initContextMenu();
  initShortcuts();

  // Khởi tạo xác thực & hiển thị popup đăng nhập bắt buộc
  initAuth();

  // Tự động làm mới thống kê mỗi 30 giây (chỉ khi đã đăng nhập)
  setInterval(() => {
    if (state.currentUser) {
      loadHeaderStats(state.activeTab);
    }
  }, 30000);
});

// Phím tắt bàn phím tiện ích (F5 làm mới)
function initShortcuts() {
  document.addEventListener('keydown', (e) => {
    if (e.key === 'F5') {
      e.preventDefault();
      if (state.currentUser) {
        refreshAllData();
      }
    }
  });
}

// =========================================================================
// 0. XÁC THỰC NGƯỜI DÙNG & BẢO MẬT PHIÊN LÀM VIỆC (ADMIN / MINHHOANG)
// =========================================================================
function startAppAfterLogin(user) {
  state.currentUser = user;
  const loginOverlay = document.getElementById('loginOverlay');
  if (loginOverlay) loginOverlay.style.display = 'none';
  applyUserPermissions(user);

  // Chỉ khi đã xác thực tài khoản thành công mới bắt đầu nạp dữ liệu vào ứng dụng
  loadLANInfo();
  loadFilterOptions();
  loadLoaiVbOptions();
  loadTaskFilterOptions();
  if (user && user.username === 'minhhoang') {
    loadThamDinhOptions();
  }
  refreshAllData();
  loadHeaderStats(state.activeTab);
}

function applyUserPermissions(user) {
  const topTabWeb = document.getElementById('topTabWeb');
  const topTabFile = document.getElementById('topTabFile');
  const topTabThamDinh = document.getElementById('topTabThamDinh');
  const topTabTasks = document.getElementById('topTabTasks');
  const topTabSettings = document.getElementById('topTabSettings');
  const topTabTraCuuLuat = document.getElementById('topTabTraCuuLuat');
  const badgeUserInfo = document.getElementById('badgeUserInfo');
  const btnLogout = document.getElementById('btnLogout');
  const ctxMenuFileThamDinh = document.getElementById('ctxMenuFileThamDinh');

  const isMinhHoang = Boolean(user && user.username === 'minhhoang');

  if (user) {
    if (badgeUserInfo) {
      badgeUserInfo.innerText = `👤 ${user.username}`;
      badgeUserInfo.style.display = 'inline-flex';
    }
    if (btnLogout) {
      btnLogout.style.display = 'inline-flex';
    }

    if (isMinhHoang) {
      // Tài khoản minhhoang (Toàn quyền hệ thống): Hiển thị đầy đủ tất cả 5 Tab nghiệp vụ
      if (topTabWeb) topTabWeb.style.display = '';
      if (topTabFile) topTabFile.style.display = '';
      if (topTabThamDinh) topTabThamDinh.style.display = '';
      if (topTabTasks) topTabTasks.style.display = '';
      if (topTabSettings) topTabSettings.style.display = '';
      if (topTabTraCuuLuat) topTabTraCuuLuat.style.display = '';
      if (ctxMenuFileThamDinh) ctxMenuFileThamDinh.style.display = '';
    } else {
      // Tài khoản admin: Chỉ hiển thị Quản lý văn bản, Theo dõi nhắc việc và Văn bản QPPL
      if (topTabWeb) topTabWeb.style.display = 'none';
      if (topTabThamDinh) topTabThamDinh.style.display = 'none';
      if (topTabSettings) topTabSettings.style.display = 'none';
      if (topTabFile) topTabFile.style.display = '';
      if (topTabTasks) topTabTasks.style.display = '';
      if (topTabTraCuuLuat) topTabTraCuuLuat.style.display = '';
      if (ctxMenuFileThamDinh) ctxMenuFileThamDinh.style.display = 'none';

      // Nếu tab hiện tại là tab không được phép, lập tức chuyển về tab Quản lý văn bản
      if (state.activeTab === 'tab-web' || state.activeTab === 'tab-tham-dinh' || state.activeTab === 'tab-settings') {
        switchActiveTab('tab-file');
      }
    }
  } else {
    // Chưa xác thực: Khóa toàn bộ các tab và thông tin người dùng
    if (badgeUserInfo) badgeUserInfo.style.display = 'none';
    if (btnLogout) btnLogout.style.display = 'none';
    if (topTabWeb) topTabWeb.style.display = 'none';
    if (topTabFile) topTabFile.style.display = 'none';
    if (topTabThamDinh) topTabThamDinh.style.display = 'none';
    if (topTabTasks) topTabTasks.style.display = 'none';
    if (topTabSettings) topTabSettings.style.display = 'none';
    if (topTabTraCuuLuat) topTabTraCuuLuat.style.display = 'none';
    if (ctxMenuFileThamDinh) ctxMenuFileThamDinh.style.display = 'none';
  }
}

async function initAuth() {
  const loginOverlay = document.getElementById('loginOverlay');
  const loginForm = document.getElementById('loginForm');
  const btnTogglePwd = document.getElementById('btnToggleLoginPwd');
  const loginPassword = document.getElementById('loginPassword');
  const loginUsername = document.getElementById('loginUsername');
  const loginErrorMsg = document.getElementById('loginErrorMsg');
  const btnLogout = document.getElementById('btnLogout');

  // Luôn hiển thị màn hình đăng nhập bắt buộc khi vừa mở ứng dụng web
  if (loginOverlay) loginOverlay.style.display = 'flex';
  if (loginUsername) setTimeout(() => loginUsername.focus(), 150);

  // Toggle xem/ẩn mật khẩu
  if (btnTogglePwd && loginPassword) {
    btnTogglePwd.addEventListener('click', () => {
      if (loginPassword.type === 'password') {
        loginPassword.type = 'text';
        btnTogglePwd.innerText = '🔒';
      } else {
        loginPassword.type = 'password';
        btnTogglePwd.innerText = '👁';
      }
    });
  }

  // Xử lý submit form đăng nhập
  if (loginForm) {
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const username = loginUsername ? loginUsername.value.trim() : '';
      const password = loginPassword ? loginPassword.value : '';

      if (!username || !password) {
        if (loginErrorMsg) {
          loginErrorMsg.innerText = 'Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu!';
          loginErrorMsg.style.display = 'block';
        }
        return;
      }

      if (loginErrorMsg) loginErrorMsg.style.display = 'none';

      try {
        const res = await fetch('/api/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username, password })
        });
        const data = await res.json();
        if (data.success && data.user) {
          startAppAfterLogin(data.user);
        } else {
          if (loginErrorMsg) {
            loginErrorMsg.innerText = data.message || 'Sai tên đăng nhập hoặc mật khẩu!';
            loginErrorMsg.style.display = 'block';
          }
          if (loginPassword) {
            loginPassword.value = '';
            loginPassword.focus();
          }
        }
      } catch (err) {
        if (loginErrorMsg) {
          loginErrorMsg.innerText = 'Lỗi kết nối máy chủ xác thực!';
          loginErrorMsg.style.display = 'block';
        }
      }
    });
  }

  // Xử lý nút Đăng xuất
  if (btnLogout) {
    btnLogout.addEventListener('click', async () => {
      if (!confirm('Bạn có chắc chắn muốn đăng xuất tài khoản?')) return;
      try {
        await fetch('/api/logout', { method: 'POST' });
      } catch (e) { }

      state.currentUser = null;
      applyUserPermissions(null);
      if (loginOverlay) loginOverlay.style.display = 'flex';
      const badgeUserInfo = document.getElementById('badgeUserInfo');
      if (badgeUserInfo) badgeUserInfo.style.display = 'none';
      btnLogout.style.display = 'none';

      if (loginUsername) loginUsername.value = '';
      if (loginPassword) loginPassword.value = '';
      if (loginErrorMsg) loginErrorMsg.style.display = 'none';
      if (loginUsername) setTimeout(() => loginUsername.focus(), 100);
    });
  }

  // Luôn bắt buộc đăng nhập tài khoản và mật khẩu mỗi khi mở/tải lại trang web
  state.currentUser = null;
  applyUserPermissions(null);
  if (loginOverlay) loginOverlay.style.display = 'flex';
  if (loginUsername) {
    loginUsername.value = '';
    setTimeout(() => loginUsername.focus(), 150);
  }
  if (loginPassword) {
    loginPassword.value = '';
  }
  if (loginErrorMsg) loginErrorMsg.style.display = 'none';

  // Hủy phiên cũ trên server để đảm bảo an toàn tuyệt đối
  try {
    fetch('/api/logout', { method: 'POST' });
  } catch (err) { }
}

// =========================================================================
// 1. ĐIỀU HƯỚNG CÁC TAB CHÍNH & MỤC CON CÀI ĐẶT
// =========================================================================
function switchActiveTab(tabTarget) {
  if (!tabTarget) return;

  const isMinhHoang = Boolean(state.currentUser && state.currentUser.username === 'minhhoang');
  if (!isMinhHoang && (tabTarget === 'tab-settings' || tabTarget === 'tab-web' || tabTarget === 'tab-tham-dinh')) {
    tabTarget = 'tab-file';
  }

  const tabs = document.querySelectorAll('.top-nav-bar .top-tab');
  tabs.forEach(t => {
    t.classList.toggle('active', t.getAttribute('data-tab') === tabTarget);
  });

  state.activeTab = tabTarget;

  document.querySelectorAll('.tab-pane').forEach(pane => {
    pane.classList.remove('active');
  });

  const activePane = document.getElementById(`pane-${tabTarget}`);
  if (activePane) {
    activePane.classList.add('active');
  }

  // Kích hoạt nạp dữ liệu và cập nhật badge header khi chuyển tab
  loadHeaderStats(tabTarget);
  switch (tabTarget) {
    case 'tab-web':
      loadWebDocuments();
      break;
    case 'tab-file':
      loadFileDocuments();
      break;
    case 'tab-tham-dinh':
      loadThamDinhData();
      break;
    case 'tab-tasks':
      loadTaskFilterOptions();
      loadTasksData();
      break;
    case 'tab-settings':
      switchSettingsSubtab(state.settings.activeSubtab || 'scanner');
      break;
  }
}

function initTopNavigation() {
  const tabs = document.querySelectorAll('.top-nav-bar .top-tab');
  tabs.forEach(tab => {
    tab.addEventListener('click', (e) => {
      e.preventDefault();
      const tabTarget = tab.getAttribute('data-tab');
      if (!tabTarget || tabTarget === state.activeTab) return;
      switchActiveTab(tabTarget);
    });
  });

  // Nút làm mới trên Header
  const btnRefresh = document.getElementById('btnRefresh');
  if (btnRefresh) {
    btnRefresh.addEventListener('click', () => {
      refreshAllData();
    });
  }
}

// Thiết lập chuyển đổi 2 mục con trong Tab Cài đặt (1: Quét file, 2: Đồng bộ VBDH)
function initSettingsSubtabs() {
  document.querySelectorAll('.settings-subtab').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const sub = btn.getAttribute('data-subtab');
      switchSettingsSubtab(sub);
    });
  });
}

function switchSettingsSubtab(subtab) {
  state.settings.activeSubtab = subtab || 'scanner';
  const target = state.settings.activeSubtab;

  // Cập nhật trạng thái active trên nút subnav
  document.querySelectorAll('.settings-subtab').forEach(b => {
    b.classList.toggle('active', b.getAttribute('data-subtab') === target);
  });

  // Ẩn/Hiện nội dung mục con: 1. Quét thư mục file (scanner), 2. Đồng bộ & Quét VBDH (sync)
  const subSync = document.getElementById('subpane-settings-sync');
  const subScanner = document.getElementById('subpane-settings-scanner');

  if (target === 'scanner') {
    if (subScanner) subScanner.style.display = 'block';
    if (subSync) subSync.style.display = 'none';
    loadScanFolders();
    loadPendingFiles();
  } else if (target === 'sync') {
    if (subScanner) subScanner.style.display = 'none';
    if (subSync) subSync.style.display = 'block';
    loadSyncAccounts();
    loadSyncHistory();
    loadSyncScheduleSettings();
  }
}

function refreshAllData() {
  loadHeaderStats(state.activeTab);
  loadLANInfo();
  loadFilterOptions();
  loadLoaiVbOptions();

  const isMinhHoang = Boolean(state.currentUser && state.currentUser.username === 'minhhoang');

  if (state.activeTab === 'tab-web') {
    if (isMinhHoang) loadWebDocuments();
  } else if (state.activeTab === 'tab-file') {
    loadFileDocuments();
  } else if (state.activeTab === 'tab-tham-dinh') {
    if (isMinhHoang) loadThamDinhData();
  } else if (state.activeTab === 'tab-tasks') {
    loadTasksData();
  } else if (state.activeTab === 'tab-settings') {
    if (isMinhHoang) {
      if (state.settings.activeSubtab === 'scanner') {
        loadScanFolders();
        loadPendingFiles();
      } else {
        loadSyncAccounts();
        loadSyncHistory();
        loadSyncScheduleSettings();
      }
    }
  }

  const nowStr = new Date().toLocaleTimeString('vi-VN');
  const lblLeft = document.getElementById('lblStatusLeft');
  if (lblLeft) lblLeft.innerText = `[${nowStr}] Đã làm mới toàn bộ dữ liệu CSDL!`;
}

// =========================================================================
// 2. TAB 1: 🌐 TRA CỨU VĂN BẢN WEB (VBDH - PHẦN MỀM 1)
// =========================================================================
function initTab1Web() {
  const txtSearch = document.getElementById('txtSearchWeb');
  const selAccount = document.getElementById('selAccountWeb');
  const selStatus = document.getElementById('selStatusWeb');
  const selDonVi = document.getElementById('selDonViWeb');
  const btnSearch = document.getElementById('btnSearchWeb');
  const btnClear = document.getElementById('btnClearWebFilter');
  const btnExcel = document.getElementById('btnExportExcelWeb');
  const btnCopy = document.getElementById('btnCopyTableWeb');
  const btnDetail = document.getElementById('btnViewDetailWeb');

  if (txtSearch) {
    txtSearch.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        state.web.query = txtSearch.value.trim();
        loadWebDocuments();
      }
    });
  }

  if (btnSearch) {
    btnSearch.addEventListener('click', () => {
      state.web.query = txtSearch ? txtSearch.value.trim() : '';
      loadWebDocuments();
    });
  }

  if (btnClear) {
    btnClear.addEventListener('click', clearWebFilters);
  }

  if (selAccount) {
    selAccount.addEventListener('change', (e) => {
      state.web.account = e.target.value;
      loadWebDocuments();
    });
  }

  if (selStatus) {
    selStatus.addEventListener('change', (e) => {
      const val = e.target.value;
      state.web.status = val || 'Tất cả trạng thái';
      document.querySelectorAll('#pane-tab-web [data-st]').forEach(p => {
        p.classList.toggle('active', p.getAttribute('data-st') === state.web.status);
      });
      loadWebDocuments();
    });
  }

  if (selDonVi) {
    selDonVi.addEventListener('change', (e) => {
      state.web.donVi = e.target.value;
      loadWebDocuments();
    });
  }

  // Pills Độ mật
  document.querySelectorAll('#pane-tab-web [data-mat]').forEach(pill => {
    pill.addEventListener('click', () => {
      document.querySelectorAll('#pane-tab-web [data-mat]').forEach(p => p.classList.remove('active'));
      pill.classList.add('active');
      state.web.doMat = pill.getAttribute('data-mat');
      loadWebDocuments();
    });
  });

  // Pills Trạng thái
  document.querySelectorAll('#pane-tab-web [data-st]').forEach(pill => {
    pill.addEventListener('click', () => {
      document.querySelectorAll('#pane-tab-web [data-st]').forEach(p => p.classList.remove('active'));
      pill.classList.add('active');
      const val = pill.getAttribute('data-st');
      state.web.status = val;
      if (selStatus) {
        selStatus.value = (val === 'Tất cả trạng thái' ? '' : val);
      }
      loadWebDocuments();
    });
  });

  if (btnExcel) {
    btnExcel.addEventListener('click', exportExcelWeb);
  }

  if (btnCopy) {
    btnCopy.addEventListener('click', copyWebTableClipboard);
  }

  if (btnDetail) {
    btnDetail.addEventListener('click', () => {
      if (state.web.selectedDoc) {
        openDocDetail(state.web.selectedDoc.id);
      } else {
        alert('Vui lòng chọn một văn bản trong danh sách để xem chi tiết.');
      }
    });
  }

  // Checkbox Có hạn trên Tab 1 tra cứu văn bản
  const chkWebCoHan = document.getElementById('chkWebCoHan');
  if (chkWebCoHan) {
    chkWebCoHan.addEventListener('change', (e) => {
      if (state.web.selectedDoc) {
        // Có văn bản đang chọn -> toggle cờ có thời hạn của văn bản đó
        toggleDocDeadlineAction(state.web.selectedDoc, 'web');
      } else {
        alert('Vui lòng bấm chọn một văn bản trong bảng danh sách để đánh dấu Có thời hạn!');
        chkWebCoHan.checked = false;
      }
    });
  }
}

function clearWebFilters() {
  const txtSearch = document.getElementById('txtSearchWeb');
  const selAccount = document.getElementById('selAccountWeb');
  const selStatus = document.getElementById('selStatusWeb');
  const selDonVi = document.getElementById('selDonViWeb');
  const chkWebCoHan = document.getElementById('chkWebCoHan');

  if (txtSearch) txtSearch.value = '';
  if (selAccount) selAccount.value = '';
  if (selStatus) selStatus.value = '';
  if (selDonVi) selDonVi.value = '';
  if (chkWebCoHan) chkWebCoHan.checked = false;

  state.web.query = '';
  state.web.account = '';
  state.web.status = 'Tất cả trạng thái';
  state.web.donVi = '';
  state.web.doMat = 'Tất cả độ mật';
  state.web.coThoiHanOnly = false;

  document.querySelectorAll('#pane-tab-web [data-mat]').forEach(p => {
    p.classList.toggle('active', p.getAttribute('data-mat') === 'Tất cả độ mật');
  });
  document.querySelectorAll('#pane-tab-web [data-st]').forEach(p => {
    p.classList.toggle('active', p.getAttribute('data-st') === 'Tất cả trạng thái');
  });

  loadWebDocuments();
}

async function loadWebDocuments() {
  const tbody = document.getElementById('tableWebDocsBody');
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding:30px; color:#64748b;">⏳ Đang tải dữ liệu văn bản từ Cổng điều hành BCA...</td></tr>`;

  try {
    const rawAcc = state.web.account ? state.web.account.split(' (')[0].replace('👤', '').trim() : '';
    const rawSt = state.web.status.replace('📌', '').replace('✅', '').replace('⏳', '').replace('⏱️', '').trim();
    const isCoHan = (rawSt === 'Có hạn' || Boolean(state.web.coThoiHanOnly));
    const stParam = (rawSt.includes('Tất cả') || isCoHan ? '' : rawSt);
    const dmParam = (state.web.doMat.includes('Tất cả') ? '' : state.web.doMat);
    const dvParam = state.web.donVi ? state.web.donVi.replace('🏢', '').trim() : '';

    const params = new URLSearchParams({
      source_type: 'web',
      query: state.web.query,
      do_mat: dmParam,
      trang_thai_vb: stParam,
      account: rawAcc,
      don_vi_gui: dvParam,
      limit: 2500 // Nạp toàn bộ dữ liệu như Desktop App
    });
    if (isCoHan) {
      params.append('co_thoi_han', '1');
    }

    const res = await fetch(`/api/documents?${params.toString()}`);
    const data = await res.json();

    if (!data.success) {
      tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding:30px; color:#dc2626;">Lỗi khi tải dữ liệu!</td></tr>`;
      return;
    }

    state.web.documents = data.data || [];
    renderWebTable();
    loadTab1Stats();
    loadHeaderStats('tab-web');
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding:30px; color:#dc2626;">Lỗi kết nối máy chủ!</td></tr>`;
  }
}

function renderWebTable() {
  const tbody = document.getElementById('tableWebDocsBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (state.web.documents.length === 0) {
    tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding:45px; color:#94a3b8; font-size:12.5px;">Không có văn bản Web nào phù hợp với bộ lọc hiện tại.</td></tr>`;
    return;
  }

  state.web.documents.forEach((doc, idx) => {
    const tr = document.createElement('tr');
    tr.setAttribute('data-id', doc.id);

    if (state.web.selectedDoc && state.web.selectedDoc.id === doc.id) {
      tr.classList.add('row-selected');
    }

    // Độ mật Badge
    const dm = doc.do_mat || 'Không mật';
    let badgeMatHtml = `<span class="badge-domat" style="background:#f1f5f9; color:#475569; border:1px solid #cbd5e1;">⚪ Không mật</span>`;
    if (dm.includes('Tuyệt mật') || dm.startsWith('A')) {
      badgeMatHtml = `<span class="badge-domat a">🔴 A - Tuyệt mật</span>`;
    } else if (dm.includes('Tối mật') || dm.startsWith('B')) {
      badgeMatHtml = `<span class="badge-domat b">🟠 B - Tối mật</span>`;
    } else if (dm.includes('Mật') || dm.startsWith('C')) {
      badgeMatHtml = `<span class="badge-domat c">🔵 C - Mật</span>`;
    }

    // Trạng thái Badge
    const st = doc.trang_thai_vb || doc.trang_thai_xu_ly || 'Đang xử lý';
    let statusPillClass = 'doing';
    if (st.includes('Hoàn thành') || st.includes('Đã thực hiện') || st.includes('Đã ban hành')) {
      statusPillClass = 'done';
    } else if (st.includes('Chưa thực hiện')) {
      statusPillClass = 'pending';
    }

    const soHienThi = doc.so_den || doc.so_di || '';
    const ngayHienThi = doc.ngay_nhan_vb || doc.ngay_ban_hanh || '';
    const tyPreview = (doc.trich_yeu || '').replace(/[\r\n]+/g, ' ');
    const paPreview = (doc.phuong_an_de_xuat || '').replace(/[\r\n]+/g, ' | ');

    const directFp = doc.file_path || doc.file_du_thao || doc.file_phat_hanh || '';
    const linkedFiles = Array.isArray(doc.cross_files) ? doc.cross_files : [];
    const firstLinked = linkedFiles.length > 0 ? linkedFiles[0] : null;
    const openTargetPath = directFp || (firstLinked ? (firstLinked.resolved_path || firstLinked.path || '') : '');
    const openTargetWeb = firstLinked ? (firstLinked.web_url || '') : '';
    const crossCount = doc.cross_links_count || 0;

    let extraBadges = '';
    if (openTargetPath || openTargetWeb) {
      extraBadges += ` <button type="button" class="btn btn-sm" style="padding:1px 6px; font-size:10.5px; background:#dcfce7; color:#15803d; border:1px solid #86efac; margin-left:3px;" title="Mở tệp đính kèm (${escapeHtml(firstLinked ? firstLinked.from_tab : 'Trực tiếp')})" onclick="event.stopPropagation(); openLocalFile('${escapeJs(openTargetPath)}', '${escapeJs(openTargetWeb)}')">📂</button>`;
    }
    if (crossCount > 0) {
      extraBadges += ` <button type="button" class="btn btn-sm" style="padding:1px 6px; font-size:10.5px; background:#e0e7ff; color:#1e40af; border:1px solid #c7d2fe; margin-left:2px; font-weight:700;" title="Xem ${crossCount} mục liên kết cùng Số hiệu & Ngày ban hành" onclick="event.stopPropagation(); openCrossLinksModal({tab:'web', id:${doc.id}, code:'${escapeJs(doc.so_ky_hieu_vb || '')}', date:'${escapeJs(doc.ngay_ban_hanh || doc.ngay_nhan_vb || '')}', title:'${escapeJs(doc.so_ky_hieu_vb || '')}'})">🔗${crossCount}</button>`;
    }

    tr.innerHTML = `
      <td class="col-stt">${idx + 1}</td>
      <td style="text-align:center; font-weight:700;">${escapeHtml(soHienThi)}</td>
      <td style="text-align:center;">${badgeMatHtml}</td>
      <td><strong>${escapeHtml(doc.so_ky_hieu_vb || '')}</strong>${extraBadges}</td>
      <td>${escapeHtml(doc.don_vi_gui || '')}</td>
      <td>${escapeHtml(tyPreview)}</td>
      <td><div class="pa-box">${formatPhuongAnDeXuat(doc.phuong_an_de_xuat)}</div></td>
      <td style="text-align:center;">${escapeHtml(ngayHienThi)}</td>
      <td style="text-align:center;"><span class="status-pill ${statusPillClass}">${escapeHtml(st)}</span></td>
      <td><span style="font-size:11px; color:#166534; font-weight:600;">👤 ${escapeHtml(doc.accounts || '')}</span></td>
    `;

    // Click chọn dòng
    tr.addEventListener('click', () => {
      selectWebDoc(doc);
    });

    // Double click xem chi tiết
    tr.addEventListener('dblclick', () => {
      openDocDetail(doc.id);
    });

    // Chuột phải mở menu ngữ cảnh
    tr.addEventListener('contextmenu', (e) => {
      e.preventDefault();
      selectWebDoc(doc);
      showWebContextMenu(e.clientX, e.clientY);
    });

    tbody.appendChild(tr);
  });
}

function selectWebDoc(doc) {
  state.web.selectedDoc = doc;
  document.querySelectorAll('#tableWebDocsBody tr').forEach(r => r.classList.remove('row-selected'));
  const rowEl = document.querySelector(`#tableWebDocsBody tr[data-id="${doc.id}"]`);
  if (rowEl) rowEl.classList.add('row-selected');

  const chkWebCoHan = document.getElementById('chkWebCoHan');
  if (chkWebCoHan) {
    chkWebCoHan.checked = (doc.co_thoi_han === 1);
  }

  const dm = doc.do_mat || 'Không mật';
  const sd = doc.so_den || '';
  const skh = doc.so_ky_hieu_vb || '';
  const dv = doc.don_vi_gui || '';
  const lblSelected = document.getElementById('lblStatusSelected');
  if (lblSelected) {
    lblSelected.innerText = `Đang chọn: Số đến ${sd} | [${dm}] | ${skh} - ${dv}`;
  }
}

// =========================================================================
// THỐNG KÊ (STATS) - ĐỒNG BỘ 100% NỘI DUNG VỚI DESKTOP
// =========================================================================
async function loadHeaderStats(targetTab) {
  const tab = targetTab || state.activeTab || 'tab-web';
  const badge = document.getElementById('badgeStatTotal');
  const btnRefresh = document.getElementById('btnRefresh');
  const topNavRight = document.querySelector('.top-nav-right');

  // Khi mở Tab 4: Cài đặt -> Không hiển thị số lượng văn bản và ô làm mới
  if (tab === 'tab-settings') {
    if (badge) badge.style.display = 'none';
    if (btnRefresh) btnRefresh.style.display = 'none';
    return;
  }

  // Đảm bảo hiển thị lại nút làm mới và badge ở góc phải cho Tab 1, 2, 3
  if (badge) badge.style.display = '';
  if (btnRefresh) btnRefresh.style.display = '';

  try {
    if (tab === 'tab-web') {
      const res = await fetch('/api/stats?source_type=web');
      const data = await res.json();
      if (data.success && badge) {
        badge.innerText = `📊 ${data.stats.total || 0} Văn bản`;
      }
    } else if (tab === 'tab-file') {
      const res = await fetch('/api/stats?source_type=file');
      const data = await res.json();
      if (data.success && badge) {
        badge.innerText = `📊 ${data.stats.total || 0} Văn bản`;
      }
    } else if (tab === 'tab-tham-dinh') {
      const res = await fetch('/api/tham-dinh/stats');
      const data = await res.json();
      if (data.success && badge) {
        badge.innerText = `⚖️ ${data.stats?.total || 0} Hồ sơ`;
      }
    } else if (tab === 'tab-tracuu-luat') {
      try {
        const res = await fetch('/lexmaster/api/search?limit=1');
        const data = await res.json();
        if (badge) {
          badge.innerText = `⚖️ ${data.total || 0} Văn bản QPPL`;
        }
      } catch (e) { }
    } else if (tab === 'tab-tasks') {
      const res = await fetch('/api/nhac-viec');
      const data = await res.json();
      if (data.success && badge) {
        badge.innerText = `🔔 ${data.total || 0} Việc theo dõi`;
      }
    }
  } catch (e) {
    console.error('Lỗi khi tải thống kê header:', e);
  }
}

// Cập nhật số liệu trên các nút Pill cho riêng văn bản Web (Khớp desktop)
async function loadTab1Stats() {
  try {
    const rawAcc = state.web.account || '';
    const accParam = (rawAcc && !rawAcc.includes('Tất cả')) ? encodeURIComponent(rawAcc.replace('👤', '').split(' (')[0].trim()) : '';
    const res = await fetch(`/api/stats?source_type=web&account=${accParam}`);
    const data = await res.json();
    if (!data.success) return;

    const stats = data.stats;
    const totalAll = stats.total || 0;
    const cDone = (stats.status && stats.status['Hoàn thành']) || 0;
    const cDoing = (stats.status && stats.status['Đang xử lý']) || 0;
    const cB = (stats.do_mat && stats.do_mat['B - Tối mật']) || 0;
    const cC = (stats.do_mat && stats.do_mat['C - Mật']) || 0;
    const cNone = (stats.do_mat && stats.do_mat['Không mật']) || 0;

    const pMatAll = document.getElementById('pillMatAll');
    if (pMatAll) pMatAll.innerText = `Tất cả (${totalAll})`;
    const pMatB = document.getElementById('pillMatB');
    if (pMatB) pMatB.innerText = `🟠 Tối mật (${cB})`;
    const pMatC = document.getElementById('pillMatC');
    if (pMatC) pMatC.innerText = `🔵 Mật (${cC})`;
    const pMatNone = document.getElementById('pillMatNone');
    if (pMatNone) pMatNone.innerText = `⚪ Không mật (${cNone})`;

    const pStAll = document.getElementById('pillStAll');
    if (pStAll) pStAll.innerText = `Tất cả (${totalAll})`;
    const pStDoing = document.getElementById('pillStDoing');
    if (pStDoing) pStDoing.innerText = `⏳ Đang xử lý (${cDoing})`;
    const pStDone = document.getElementById('pillStDone');
    if (pStDone) pStDone.innerText = `✅ Hoàn thành (${cDone})`;
    const cCoHan = stats.co_thoi_han || 0;
    const pStCoHan = document.getElementById('pillStCoHan');
    if (pStCoHan) pStCoHan.innerText = `⏱️ Có hạn (${cCoHan})`;
  } catch (e) {
    console.error(e);
  }
}

function exportExcelWeb() {
  if (!state.web.documents || state.web.documents.length === 0) {
    alert('Không có dữ liệu để xuất Excel.');
    return;
  }
  const selAcc = document.getElementById('selAccountWeb');
  let rawAcc = selAcc ? selAcc.value.trim() : (state.web.account || '');
  if (!rawAcc || rawAcc.includes('Tất cả')) {
    rawAcc = '';
  } else {
    rawAcc = rawAcc.replace('👤', '').split(' (')[0].trim();
  }
  const rawSt = state.web.status ? state.web.status.replace('📌', '').replace('✅', '').replace('⏳', '').trim() : '';
  const stParam = (rawSt.includes('Tất cả') ? '' : rawSt);
  const dmParam = (state.web.doMat && !state.web.doMat.includes('Tất cả') ? state.web.doMat : '');
  const dvParam = state.web.donVi ? state.web.donVi.replace('🏢', '').trim() : '';

  const params = new URLSearchParams({
    source_type: 'web',
    query: state.web.query || '',
    do_mat: dmParam,
    trang_thai_vb: stParam,
    account: rawAcc,
    don_vi_gui: dvParam
  });
  window.open(`/api/export/excel?${params.toString()}`, '_blank');
}

function copyWebTableClipboard() {
  const docsToCopy = state.web.selectedDoc ? [state.web.selectedDoc] : state.web.documents;
  if (!docsToCopy || docsToCopy.length === 0) {
    alert('Không có dữ liệu để sao chép.');
    return;
  }

  const lines = ['TT\tSố đến\tĐộ mật\tSố ký hiệu VB\tĐơn vị gửi\tTrích yếu\tPhương án đề xuất\tNgày nhận VB\tTrạng thái VB'];
  docsToCopy.forEach((d, i) => {
    const dm = d.do_mat || 'Không mật';
    const sd = d.so_den || '';
    const skh = d.so_ky_hieu_vb || '';
    const dv = d.don_vi_gui || '';
    const ty = (d.trich_yeu || '').replace(/[\r\n\t]+/g, ' ');
    const pa = (d.phuong_an_de_xuat || '').replace(/[\r\n\t]+/g, ' | ');
    const nn = d.ngay_nhan_vb || d.ngay_ban_hanh || '';
    const st = d.trang_thai_vb || '';
    lines.push(`${i + 1}\t${sd}\t${dm}\t${skh}\t${dv}\t${ty}\t${pa}\t${nn}\t${st}`);
  });

  const fullText = lines.join('\n');
  navigator.clipboard.writeText(fullText).then(() => {
    alert(`Đã sao chép ${docsToCopy.length} văn bản vào Clipboard (có thể dán trực tiếp vào Excel).`);
  }).catch(() => {
    alert('Không thể sao chép vào Clipboard!');
  });
}

// =========================================================================
// CONTEXT MENU (CHUỘT PHẢI CHO TAB 1 & TAB 2 KHỚP DESKTOP)
// =========================================================================
async function toggleDocDeadlineAction(doc, source) {
  if (!doc || !doc.id) return;
  try {
    const res = await fetch(`/api/documents/${doc.id}/toggle-co-thoi-han`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });
    const d = await res.json();
    if (d.success) {
      doc.co_thoi_han = d.co_thoi_han;
      const chkWebCoHan = document.getElementById('chkWebCoHan');
      if (chkWebCoHan && state.web.selectedDoc && state.web.selectedDoc.id === doc.id) {
        chkWebCoHan.checked = (d.co_thoi_han === 1);
      }
      const chkFileCoHan = document.getElementById('form_chk_cothoihan');
      if (chkFileCoHan && state.file.selectedDoc && state.file.selectedDoc.id === doc.id) {
        chkFileCoHan.checked = (d.co_thoi_han === 1);
      }
      const sh = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || `ID: ${doc.id}`;
      const msg = d.co_thoi_han === 1
        ? `Đã đánh dấu văn bản [${sh}] CÓ THỜI HẠN (đã đưa vào Bảng theo dõi chỉ đạo)!`
        : `Đã bỏ đánh dấu Có thời hạn cho văn bản [${sh}]`;
      const lbl = document.getElementById('lblStatusLeft');
      if (lbl) lbl.innerText = msg;
      alert(msg);

      loadTaskFilterOptions();
      if (source === 'web') {
        loadWebDocuments();
      } else {
        loadFileDocuments();
      }
    } else {
      alert('Không thể cập nhật cờ thời hạn: ' + (d.message || 'Lỗi server'));
    }
  } catch (err) {
    console.error('Lỗi khi đổi cờ thời hạn:', err);
    alert('Lỗi kết nối máy chủ khi cập nhật thời hạn!');
  }
}

function initContextMenu() {
  document.addEventListener('click', (e) => {
    const webMenu = document.getElementById('webContextMenu');
    if (webMenu && !webMenu.contains(e.target)) {
      webMenu.style.display = 'none';
    }
    const fileMenu = document.getElementById('fileContextMenu');
    if (fileMenu && !fileMenu.contains(e.target)) {
      fileMenu.style.display = 'none';
    }
  });
}

function showWebContextMenu(x, y) {
  const menu = document.getElementById('webContextMenu');
  if (!menu) return;
  menu.style.display = 'block';
  menu.style.left = `${Math.min(x, window.innerWidth - 210)}px`;
  menu.style.top = `${Math.min(y, window.innerHeight - 200)}px`;
}

function showFileContextMenu(x, y) {
  const menu = document.getElementById('fileContextMenu');
  if (!menu) return;
  menu.style.display = 'block';
  menu.style.left = `${Math.min(x, window.innerWidth - 210)}px`;
  menu.style.top = `${Math.min(y, window.innerHeight - 200)}px`;
}

function triggerFileContext(action) {
  const menu = document.getElementById('fileContextMenu');
  if (menu) menu.style.display = 'none';

  const doc = state.file.selectedDoc;
  if (!doc) return;

  switch (action) {
    case 'view':
      openDocDetail(doc.id);
      break;
    case 'open_linked_file': {
      const fpath = doc.file_path || doc.file_du_thao || doc.file_phat_hanh || '';
      const lf = Array.isArray(doc.cross_files) && doc.cross_files.length > 0 ? doc.cross_files[0] : null;
      if (fpath) {
        openLocalFile(fpath);
      } else if (lf) {
        openLocalFile(lf.resolved_path || lf.path || '', lf.web_url || '');
      } else {
        alert('Chưa có tệp đính kèm trực tiếp hay từ mục liên kết nào!');
      }
      break;
    }
    case 'view_cross_links':
      openCrossLinksModal({
        tab: 'web',
        id: doc.id,
        code: doc.so_ky_hieu_vb || '',
        date: doc.ngay_ban_hanh || doc.ngay_nhan_vb || '',
        title: doc.so_ky_hieu_vb || doc.trich_yeu || ''
      });
      break;
    case 'toggle_deadline':
      toggleDocDeadlineAction(doc, 'file');
      break;
    case 'tham_dinh_van_ban':
      if (!state.currentUser || state.currentUser.username !== 'minhhoang') {
        alert('Chỉ tài khoản minhhoang mới có quyền thực hiện thẩm định văn bản!');
        return;
      }
      createThamDinhFromDocAction(doc, 'file');
      break;
    case 'theo_doi_chi_dao': {
      const topTabTasks = document.getElementById('topTabTasks');
      if (topTabTasks) topTabTasks.click();
      addNewTask();
      const sh = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || '';
      const ty = doc.trich_yeu || '';
      const inpVb = document.getElementById('td_vb_chidao');
      const inpNd = document.getElementById('td_noidung');
      const inpVbId = document.getElementById('td_vb_chi_dao_id');
      const inpDv = document.getElementById('td_donvi');
      if (inpVb) inpVb.value = sh;
      if (inpNd) inpNd.value = ty;
      if (inpVbId) inpVbId.value = doc.id;
      if (inpDv) inpDv.focus();
      const lblSelected = document.getElementById('lblStatusSelected');
      if (lblSelected) lblSelected.innerText = `Đang tạo theo dõi chỉ đạo từ VB: ${sh}`;
      break;
    }
    case 'open_file': {
      const fpath = doc.file_path || doc.file_du_thao || doc.file_phat_hanh || '';
      const lf = Array.isArray(doc.cross_files) && doc.cross_files.length > 0 ? doc.cross_files[0] : null;
      if (fpath) {
        openLocalFile(fpath);
      } else if (lf) {
        openLocalFile(lf.resolved_path || lf.path || '', lf.web_url || '');
      } else {
        alert('Văn bản này (và các mục liên kết) chưa có file đính kèm trên máy!');
      }
      break;
    }
    case 'view_cross_links':
      openCrossLinksModal({
        tab: 'file',
        id: doc.id,
        code: doc.so_ky_hieu_vb || '',
        date: doc.ngay_ban_hanh || doc.ngay_nhan_vb || '',
        title: doc.so_ky_hieu_vb || doc.trich_yeu || ''
      });
      break;
    case 'copy_skh':
      if (doc.so_ky_hieu_vb || doc.so_den || doc.so_di) {
        navigator.clipboard.writeText(doc.so_ky_hieu_vb || doc.so_den || doc.so_di);
        document.getElementById('lblStatusLeft').innerText = `Đã sao chép số ký hiệu.`;
      }
      break;
    case 'copy_ty':
      if (doc.trich_yeu) {
        navigator.clipboard.writeText(doc.trich_yeu);
        document.getElementById('lblStatusLeft').innerText = `Đã sao chép trích yếu.`;
      }
      break;
  }
}

function triggerWebContext(action) {
  const menu = document.getElementById('webContextMenu');
  if (menu) menu.style.display = 'none';

  const doc = state.web.selectedDoc;
  if (!doc) return;

  switch (action) {
    case 'view':
      openDocDetail(doc.id);
      break;
    case 'open_linked_file': {
      const fpath = doc.file_path || doc.file_du_thao || doc.file_phat_hanh || '';
      const lf = Array.isArray(doc.cross_files) && doc.cross_files.length > 0 ? doc.cross_files[0] : null;
      if (fpath) {
        openLocalFile(fpath);
      } else if (lf) {
        openLocalFile(lf.resolved_path || lf.path || '', lf.web_url || '');
      } else {
        alert('Chưa có tệp đính kèm trực tiếp hay từ mục liên kết nào!');
      }
      break;
    }
    case 'view_cross_links':
      openCrossLinksModal({
        tab: 'web',
        id: doc.id,
        code: doc.so_ky_hieu_vb || '',
        date: doc.ngay_ban_hanh || doc.ngay_nhan_vb || '',
        title: doc.so_ky_hieu_vb || doc.trich_yeu || ''
      });
      break;
    case 'toggle_deadline':
      toggleDocDeadlineAction(doc, 'web');
      break;
    case 'tham_dinh_van_ban':
      createThamDinhFromDocAction(doc, 'web');
      break;
    case 'theo_doi_chi_dao': {
      const topTabTasks = document.getElementById('topTabTasks');
      if (topTabTasks) topTabTasks.click();
      addNewTask();
      const sh = doc.so_ky_hieu_vb || doc.so_den || '';
      const ty = doc.trich_yeu || '';
      const inpVb = document.getElementById('td_vb_chidao');
      const inpNd = document.getElementById('td_noidung');
      const inpVbId = document.getElementById('td_vb_chi_dao_id');
      const inpDv = document.getElementById('td_donvi');
      if (inpVb) inpVb.value = sh;
      if (inpNd) inpNd.value = ty;
      if (inpVbId) inpVbId.value = doc.id;
      if (inpDv) inpDv.focus();
      const lblSelected = document.getElementById('lblStatusSelected');
      if (lblSelected) lblSelected.innerText = `Đang tạo theo dõi chỉ đạo từ VB: ${sh}`;
      break;
    }
    case 'copy_skh':
      if (doc.so_ky_hieu_vb) {
        navigator.clipboard.writeText(doc.so_ky_hieu_vb);
        document.getElementById('lblStatusLeft').innerText = `Đã sao chép: ${doc.so_ky_hieu_vb}`;
      }
      break;
    case 'copy_ty':
      if (doc.trich_yeu) {
        navigator.clipboard.writeText(doc.trich_yeu);
        document.getElementById('lblStatusLeft').innerText = `Đã sao chép trích yếu.`;
      }
      break;
    case 'copy_pa':
      if (doc.phuong_an_de_xuat) {
        navigator.clipboard.writeText(doc.phuong_an_de_xuat);
        document.getElementById('lblStatusLeft').innerText = `Đã sao chép phương án đề xuất.`;
      }
      break;
    case 'copy_full':
      const info = `Số đến: ${doc.so_den || ''}\nĐộ mật: ${doc.do_mat || 'Không mật'}\nSố ký hiệu: ${doc.so_ky_hieu_vb || ''}\nĐơn vị gửi: ${doc.don_vi_gui || ''}\nNgày nhận: ${doc.ngay_nhan_vb || ''}\nTrạng thái: ${doc.trang_thai_vb || ''}\n\nTrích yếu:\n${doc.trich_yeu || ''}\n\nPhương án đề xuất:\n${doc.phuong_an_de_xuat || ''}`;
      navigator.clipboard.writeText(info);
      document.getElementById('lblStatusLeft').innerText = `Đã sao chép toàn bộ thông tin văn bản.`;
      break;
    case 'export_excel':
      exportExcelWeb();
      break;
  }
}

// =========================================================================
// 3. TAB 2: ⚡ ĐỒNG BỘ & QUÉT VBDH
// =========================================================================
function initTab2Sync() {
  const btnSelectAll = document.getElementById('btnSelectAllSyncAccounts');
  const btnDeselectAll = document.getElementById('btnDeselectAllSyncAccounts');
  const btnStart = document.getElementById('btnStartSync');
  const btnStop = document.getElementById('btnStopSync');
  const btnOpenPaste = document.getElementById('btnOpenPasteModal');
  const btnSaveSchedule = document.getElementById('btnSaveSchedule');
  const btnSubmitPaste = document.getElementById('btnSubmitPaste');

  const btnOpenAddAccount = document.getElementById('btnOpenAddAccountModal');
  const btnOpenManageAccounts = document.getElementById('btnOpenManageAccountsModal');
  const btnManageOpenAdd = document.getElementById('btnManageOpenAddAccount');
  const formAddAccount = document.getElementById('formAddAccount');
  const formEditAccount = document.getElementById('formEditAccountPassword');
  const btnToggleAddPwd = document.getElementById('btnToggleAddAccPwd');
  const btnToggleEditPwd = document.getElementById('btnToggleEditAccPwd');

  if (btnSelectAll) btnSelectAll.addEventListener('click', () => toggleAllSyncAccounts(true));
  if (btnDeselectAll) btnDeselectAll.addEventListener('click', () => toggleAllSyncAccounts(false));
  if (btnStart) btnStart.addEventListener('click', startSync);
  if (btnStop) btnStop.addEventListener('click', stopSync);
  if (btnOpenPaste) btnOpenPaste.addEventListener('click', openPasteModal);
  if (btnSaveSchedule) btnSaveSchedule.addEventListener('click', saveSyncScheduleSettings);
  if (btnSubmitPaste) btnSubmitPaste.addEventListener('click', submitPaste);

  // Mở hộp thoại thêm tài khoản đơn vị mới
  if (btnOpenAddAccount) {
    btnOpenAddAccount.addEventListener('click', () => {
      openAddAccountModal();
    });
  }

  // Mở bảng quản lý tài khoản & mật khẩu
  if (btnOpenManageAccounts) {
    btnOpenManageAccounts.addEventListener('click', () => {
      openManageAccountsModal();
    });
  }

  if (btnManageOpenAdd) {
    btnManageOpenAdd.addEventListener('click', () => {
      closeModal('modalManageAccounts');
      openAddAccountModal();
    });
  }

  // Toggle ẩn/hiện mật khẩu trong form thêm tài khoản
  if (btnToggleAddPwd) {
    btnToggleAddPwd.addEventListener('click', () => {
      const p = document.getElementById('addAccPassword');
      if (p) {
        if (p.type === 'password') {
          p.type = 'text';
          btnToggleAddPwd.innerText = '🔒';
        } else {
          p.type = 'password';
          btnToggleAddPwd.innerText = '👁';
        }
      }
    });
  }

  // Toggle ẩn/hiện mật khẩu trong form sửa mật khẩu
  if (btnToggleEditPwd) {
    btnToggleEditPwd.addEventListener('click', () => {
      const p = document.getElementById('editAccPassword');
      if (p) {
        if (p.type === 'password') {
          p.type = 'text';
          btnToggleEditPwd.innerText = '🔒';
        } else {
          p.type = 'password';
          btnToggleEditPwd.innerText = '👁';
        }
      }
    });
  }

  // Submit thêm tài khoản đơn vị mới
  if (formAddAccount) {
    formAddAccount.addEventListener('submit', async (e) => {
      e.preventDefault();
      const u = document.getElementById('addAccUsername').value.trim();
      const p = document.getElementById('addAccPassword').value.trim();
      const fn = document.getElementById('addAccFullName').value.trim();
      const errAlert = document.getElementById('addAccErrorAlert');

      if (!u || !p) {
        if (errAlert) {
          errAlert.innerText = 'Tên tài khoản và mật khẩu không được để trống!';
          errAlert.style.display = 'block';
        }
        return;
      }

      if (errAlert) errAlert.style.display = 'none';

      try {
        const res = await fetch('/api/accounts/save', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: u, password: p, full_name: fn, enabled: 1 })
        });
        const d = await res.json();
        if (d.success) {
          closeModal('modalAddAccount');
          loadSyncAccounts();
          loadFilterOptions();
          alert(`Đã thêm thành công tài khoản đơn vị mới: '${u}'!`);
        } else {
          if (errAlert) {
            errAlert.innerText = d.message || 'Lỗi khi lưu tài khoản!';
            errAlert.style.display = 'block';
          }
        }
      } catch (err) {
        if (errAlert) {
          errAlert.innerText = 'Lỗi kết nối máy chủ khi lưu tài khoản!';
          errAlert.style.display = 'block';
        }
      }
    });
  }

  // Submit cập nhật mật khẩu tài khoản
  if (formEditAccount) {
    formEditAccount.addEventListener('submit', async (e) => {
      e.preventDefault();
      const u = document.getElementById('editAccUsername').value.trim();
      const p = document.getElementById('editAccPassword').value.trim();
      const fn = document.getElementById('editAccFullName').value.trim();
      const errAlert = document.getElementById('editAccErrorAlert');

      if (!p) {
        if (errAlert) {
          errAlert.innerText = 'Mật khẩu không được để trống!';
          errAlert.style.display = 'block';
        }
        return;
      }

      if (errAlert) errAlert.style.display = 'none';

      try {
        const res = await fetch('/api/accounts/save', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username: u, password: p, full_name: fn, enabled: 1 })
        });
        const d = await res.json();
        if (d.success) {
          closeModal('modalEditAccountPassword');
          loadSyncAccounts();
          loadManageAccountsTable();
          loadFilterOptions();
          alert(`Đã cập nhật mật khẩu cho tài khoản '${u}' thành công!`);
        } else {
          if (errAlert) {
            errAlert.innerText = d.message || 'Lỗi khi cập nhật mật khẩu!';
            errAlert.style.display = 'block';
          }
        }
      } catch (err) {
        if (errAlert) {
          errAlert.innerText = 'Lỗi kết nối máy chủ!';
          errAlert.style.display = 'block';
        }
      }
    });
  }
}

function openAddAccountModal() {
  const uInput = document.getElementById('addAccUsername');
  const pInput = document.getElementById('addAccPassword');
  const fnInput = document.getElementById('addAccFullName');
  const errAlert = document.getElementById('addAccErrorAlert');

  if (uInput) uInput.value = '';
  if (pInput) {
    pInput.value = '';
    pInput.type = 'password';
  }
  if (fnInput) fnInput.value = '';
  if (errAlert) errAlert.style.display = 'none';

  const btnToggle = document.getElementById('btnToggleAddAccPwd');
  if (btnToggle) btnToggle.innerText = '👁';

  openModal('modalAddAccount');
  if (uInput) uInput.focus();
}

function openManageAccountsModal() {
  openModal('modalManageAccounts');
  loadManageAccountsTable();
}

async function loadManageAccountsTable() {
  const tbody = document.getElementById('tableManageAccountsBody');
  if (!tbody) return;
  tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; padding:15px; color:#64748b;">Đang tải danh sách tài khoản...</td></tr>';

  try {
    const res = await fetch('/api/accounts');
    const data = await res.json();
    tbody.innerHTML = '';

    if (!data.data || data.data.length === 0) {
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; padding:15px; color:#94a3b8;">Chưa có tài khoản nào.</td></tr>';
      return;
    }

    data.data.forEach(acc => {
      const tr = document.createElement('tr');
      const docCount = acc.doc_count || 0;
      const countColor = docCount > 0 ? '#15803d' : '#64748b';
      const pwdMask = acc.password ? '••••••••' : '<span style="color:#94a3b8;">(Trống)</span>';

      tr.innerHTML = `
        <td><strong>${escapeHtml(acc.username)}</strong></td>
        <td>${escapeHtml(acc.full_name || acc.username)}</td>
        <td style="text-align:center;"><span style="font-weight:700; color:${countColor};">${docCount} VB</span></td>
        <td style="text-align:center; font-family:monospace;">${pwdMask}</td>
        <td style="font-size:11.5px; color:#64748b;">${escapeHtml(acc.last_status || 'Chưa quét')}</td>
        <td style="text-align:center;">
          <button type="button" class="btn btn-sm btn-primary" style="padding:2px 8px; font-size:11px; margin-right:4px;" title="Sửa mật khẩu" onclick="openEditAccountModal('${escapeJs(acc.username)}', '${escapeJs(acc.full_name || '')}')">🔑 Sửa</button>
          <button type="button" class="btn btn-sm btn-danger" style="padding:2px 6px; font-size:11px; background:#fee2e2; color:#dc2626;" title="Xóa tài khoản" onclick="deleteAccount(${acc.id}, '${escapeJs(acc.username)}')">🗑️</button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  } catch (err) {
    tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; padding:15px; color:#dc2626;">Lỗi tải dữ liệu tài khoản!</td></tr>';
  }
}

function openEditAccountModal(username, fullName) {
  const uInput = document.getElementById('editAccUsername');
  const fnInput = document.getElementById('editAccFullName');
  const pInput = document.getElementById('editAccPassword');
  const errAlert = document.getElementById('editAccErrorAlert');

  if (uInput) uInput.value = username;
  if (fnInput) fnInput.value = fullName || username;
  if (pInput) {
    pInput.value = '';
    pInput.type = 'password';
  }
  if (errAlert) errAlert.style.display = 'none';

  const btnToggle = document.getElementById('btnToggleEditAccPwd');
  if (btnToggle) btnToggle.innerText = '👁';

  openModal('modalEditAccountPassword');
  if (pInput) pInput.focus();
}

async function deleteAccount(id, username) {
  if (!confirm(`Bạn có chắc chắn muốn xóa tài khoản '${username}' khỏi danh sách quét tự động?`)) return;

  try {
    const res = await fetch('/api/accounts/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, username })
    });
    const d = await res.json();
    if (d.success) {
      alert(`Đã xóa tài khoản '${username}'!`);
      loadSyncAccounts();
      loadManageAccountsTable();
      loadFilterOptions();
    } else {
      alert(`Lỗi: ${d.message}`);
    }
  } catch (err) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function loadSyncAccounts() {
  const container = document.getElementById('syncAccountsList');
  if (!container) return;
  container.innerHTML = '<div style="color:#64748b; padding:4px;">Đang tải danh sách tài khoản...</div>';

  try {
    const res = await fetch('/api/accounts');
    const data = await res.json();
    container.innerHTML = '';

    if (!data.data || data.data.length === 0) {
      container.innerHTML = '<div style="color:#94a3b8; padding:4px;">Chưa có tài khoản nào được cấu hình.</div>';
      return;
    }

    data.data.forEach(acc => {
      const div = document.createElement('div');
      div.style = 'display:flex; align-items:center; gap:8px; margin-bottom:5px; font-size:12px; padding:3px 6px; border-radius:4px; background:#f8fafc; border:1px solid #e2e8f0;';
      const docCount = acc.doc_count || 0;
      const countColor = docCount > 0 ? '#15803d' : '#64748b';
      div.innerHTML = `
        <input type="checkbox" id="sync_acc_${acc.id}" value="${acc.username}" ${acc.enabled ? 'checked' : ''} />
        <label for="sync_acc_${acc.id}" style="cursor:pointer; flex:1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
          <strong>${escapeHtml(acc.username)}</strong> (${escapeHtml(acc.full_name || 'Cán bộ')})
        </label>
        <span style="font-weight:700; font-size:11px; color:${countColor}; background:#ffffff; padding:1px 6px; border-radius:10px; border:1px solid #cbd5e1;">${docCount} VB</span>
        <button type="button" title="Sửa mật khẩu tài khoản" class="btn btn-sm btn-secondary" style="padding:1px 6px; font-size:11px;" onclick="openEditAccountModal('${escapeJs(acc.username)}', '${escapeJs(acc.full_name || '')}')">🔑</button>
      `;
      container.appendChild(div);
    });
  } catch (e) {
    container.innerHTML = '<div style="color:#dc2626; padding:4px;">Lỗi tải danh sách tài khoản!</div>';
  }
}

async function promptEditAccountPassword(username, fullName) {
  openEditAccountModal(username, fullName);
}

function toggleAllSyncAccounts(check) {
  const chks = document.querySelectorAll('#syncAccountsList input[type="checkbox"]');
  chks.forEach(c => c.checked = check);
}

async function startSync() {
  const chks = document.querySelectorAll('#syncAccountsList input[type="checkbox"]:checked');
  const accounts = Array.from(chks).map(c => c.value);

  if (accounts.length === 0) {
    alert('Vui lòng tích chọn ít nhất một tài khoản để tiến hành quét!');
    return;
  }

  const payload = {
    accounts: accounts,
    headless: document.getElementById('chkHeadless')?.checked || false,
    stop_on_duplicates: document.getElementById('chkStopDuplicates')?.checked ?? true
  };

  try {
    const res = await fetch('/api/sync/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();

    if (data.success) {
      const bStart = document.getElementById('btnStartSync');
      const bStop = document.getElementById('btnStopSync');
      const pill = document.getElementById('lblSyncStatusPill');
      const bar = document.getElementById('syncProgressbar');

      if (bStart) bStart.disabled = true;
      if (bStop) bStop.disabled = false;
      if (pill) { pill.innerText = 'Đang quét...'; pill.className = 'status-pill pending'; }
      if (bar) bar.classList.add('active');

      state.sync.isRunning = true;
      pollSyncLogs();
    } else {
      alert('Không thể bắt đầu: ' + data.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function stopSync() {
  try {
    await fetch('/api/sync/stop', { method: 'POST' });
    const bStart = document.getElementById('btnStartSync');
    const bStop = document.getElementById('btnStopSync');
    const pill = document.getElementById('lblSyncStatusPill');

    if (bStart) bStart.disabled = false;
    if (bStop) bStop.disabled = true;
    if (pill) { pill.innerText = 'Đang dừng...'; pill.className = 'status-pill doing'; }
    state.sync.isRunning = false;
  } catch (e) {
    console.error(e);
  }
}

function pollSyncLogs() {
  if (state.sync.interval) clearInterval(state.sync.interval);
  state.sync.interval = setInterval(async () => {
    try {
      const res = await fetch('/api/sync/status');
      const data = await res.json();
      const consoleBox = document.getElementById('syncLiveConsole');

      if (consoleBox && data.logs) {
        consoleBox.innerText = data.logs.join('\n');
        consoleBox.scrollTop = consoleBox.scrollHeight;
      }

      if (!data.running && state.sync.isRunning) {
        state.sync.isRunning = false;
        clearInterval(state.sync.interval);

        const bStart = document.getElementById('btnStartSync');
        const bStop = document.getElementById('btnStopSync');
        const pill = document.getElementById('lblSyncStatusPill');
        const bar = document.getElementById('syncProgressbar');

        if (bStart) bStart.disabled = false;
        if (bStop) bStop.disabled = true;
        if (pill) { pill.innerText = 'Hoàn tất'; pill.className = 'status-pill done'; }
        if (bar) bar.classList.remove('active');

        loadSyncAccounts();
        loadSyncHistory();
        loadHeaderStats();
        loadTab1Stats();
      }
    } catch (e) {
      console.error(e);
    }
  }, 1000);
}

async function loadSyncHistory() {
  const tbody = document.getElementById('tableSyncHistoryBody');
  if (!tbody) return;

  try {
    const res = await fetch('/api/sync/history');
    const data = await res.json();
    tbody.innerHTML = '';

    if (!data.data || data.data.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:15px; color:#94a3b8;">Chưa có lịch sử đồng bộ.</td></tr>`;
      return;
    }

    data.data.forEach(h => {
      const tr = document.createElement('tr');
      const isSuccess = h.status === 'SUCCESS';
      tr.innerHTML = `
        <td style="font-size:11.5px;">${escapeHtml(h.sync_time || '')}</td>
        <td><strong>${escapeHtml(h.account || '')}</strong></td>
        <td style="text-align:center;"><span class="status-pill ${isSuccess ? 'done' : 'pending'}" style="font-size:11px;">${escapeHtml(h.status || '')}</span></td>
        <td style="text-align:center; color:#16a34a; font-weight:700;">+${h.new_count || 0}</td>
        <td style="text-align:center; color:#0284c7;">${h.updated_count || 0}</td>
        <td style="text-align:center; color:#64748b;">${h.skipped_count || 0}</td>
        <td style="font-size:11.5px; color:#475569;">${escapeHtml(h.message || '')}</td>
      `;
      tbody.appendChild(tr);
    });
  } catch (e) {
    console.error(e);
  }
}

async function loadSyncScheduleSettings() {
  try {
    const res = await fetch('/api/settings');
    const data = await res.json();
    if (!data.settings) return;

    const s = data.settings;
    const txtTime = document.getElementById('cfg_auto_sync_time');
    const chkEnabled = document.getElementById('cfg_auto_sync_enabled');
    const lblStatus = document.getElementById('lbl_sched_status');

    if (txtTime) txtTime.value = s.auto_sync_time || '07:30, 11:30, 17:00';
    const isEn = (s.auto_sync_enabled === 'true' || s.auto_sync_enabled === true);
    if (chkEnabled) chkEnabled.checked = isEn;

    if (lblStatus) {
      if (isEn) {
        lblStatus.innerText = `Trạng thái: Đang chạy ngầm theo giờ (${s.auto_sync_time || '07:30, 11:30, 17:00'})`;
        lblStatus.style.color = '#15803d';
      } else {
        lblStatus.innerText = 'Trạng thái: Đã dừng tự động quét';
        lblStatus.style.color = '#92400e';
      }
    }
  } catch (e) {
    console.error(e);
  }
}

async function saveSyncScheduleSettings() {
  const times = document.getElementById('cfg_auto_sync_time')?.value.trim() || '07:30, 11:30, 17:00';
  const isEn = document.getElementById('cfg_auto_sync_enabled')?.checked ? 'true' : 'false';

  try {
    const res = await fetch('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        auto_sync_time: times,
        auto_sync_enabled: isEn
      })
    });
    const d = await res.json();
    if (d.success) {
      alert(`Đã lưu khung giờ quét định kỳ: ${times}`);
      loadSyncScheduleSettings();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function openPasteModal() {
  document.getElementById('txtPasteArea').value = '';
  const selAcc = document.getElementById('selPasteAccount');
  if (selAcc) {
    selAcc.innerHTML = '';
    try {
      const res = await fetch('/api/accounts');
      const data = await res.json();
      data.data.forEach(a => {
        const opt = document.createElement('option');
        opt.value = a.username;
        opt.innerText = `${a.username} (${a.full_name || 'Cán bộ'})`;
        selAcc.appendChild(opt);
      });
    } catch (e) {
      console.error(e);
    }
  }
  document.getElementById('modalPaste').classList.add('active');
}

async function submitPaste() {
  const text = document.getElementById('txtPasteArea')?.value.trim();
  const acc = document.getElementById('selPasteAccount')?.value;

  if (!text) {
    alert('Vui lòng dán nội dung văn bản trước khi xử lý!');
    return;
  }

  try {
    const res = await fetch('/api/sync/paste', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text: text, account: acc })
    });
    const d = await res.json();
    if (d.success) {
      alert(`Đã xử lý xong văn bản cho tài khoản [${acc}]:\n- Thêm mới: ${d.new_count}\n- Cập nhật: ${d.updated_count}\n- Đã có (bỏ qua): ${d.skipped_count}`);
      closeModal('modalPaste');
      refreshAllData();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

// =========================================================================
// 4. TAB 3: 📝 QUẢN LÝ VB FILE (NỘI BỘ - FORM 2 DÒNG v4)
// =========================================================================
function initTab3File() {
  const btnFilter = document.getElementById('btn_filter_file');
  const btnReset = document.getElementById('btn_reset_file_filter');
  const btnExportCsv = document.getElementById('btn_export_file_csv');
  const btnSelectAll = document.getElementById('btn_select_all_file');
  const btnDeselectAll = document.getElementById('btn_deselect_all_file');
  const chkAll = document.getElementById('chkSelectAllFiles');

  if (btnFilter) btnFilter.addEventListener('click', loadFileDocuments);
  if (btnReset) btnReset.addEventListener('click', resetFileFilter);
  if (btnExportCsv) btnExportCsv.addEventListener('click', exportFileCSV);

  if (btnSelectAll) btnSelectAll.addEventListener('click', () => toggleAllFileCheckboxes(true));
  if (btnDeselectAll) btnDeselectAll.addEventListener('click', () => toggleAllFileCheckboxes(false));
  if (chkAll) chkAll.addEventListener('change', (e) => toggleAllFileCheckboxes(e.target.checked));

  const btnSave = document.getElementById('btn_file_save');
  const btnUpdate = document.getElementById('btn_file_update');
  const btnDelete = document.getElementById('btn_file_delete');
  const btnCancel = document.getElementById('btn_file_cancel');
  const btnChooseFile = document.getElementById('btn_file_choose');
  const btnLinkDocs = document.getElementById('btn_file_link');

  if (btnSave) btnSave.addEventListener('click', () => saveFileDocument(false));
  if (btnUpdate) btnUpdate.addEventListener('click', () => saveFileDocument(true));
  if (btnDelete) btnDelete.addEventListener('click', deleteFileDocument);
  if (btnCancel) btnCancel.addEventListener('click', resetFileForm);
  if (btnChooseFile) btnChooseFile.addEventListener('click', chooseFileForDoc);
  if (btnLinkDocs) btnLinkDocs.addEventListener('click', () => openLinkDocsModal('file'));

  const cbPhanLoai = document.getElementById('form_cb_phanloai');
  if (cbPhanLoai) {
    cbPhanLoai.addEventListener('change', toggleFileRelatedUi);
  }

  const txtSearch = document.getElementById('txt_search_file');
  if (txtSearch) {
    txtSearch.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') loadFileDocuments();
    });
  }

  // Lắng nghe chọn ngày Từ - Đến để tự động lọc
  const txtFileTu = document.getElementById('txt_file_tu');
  const txtFileDen = document.getElementById('txt_file_den');
  if (txtFileTu) {
    txtFileTu.addEventListener('change', loadFileDocuments);
  }
  if (txtFileDen) {
    txtFileDen.addEventListener('change', loadFileDocuments);
  }
}

function toggleFileRelatedUi() {
  const isDen = document.getElementById('form_cb_phanloai').value === 'Văn bản Đến';
  const cbChuKy = document.getElementById('form_cb_chuky');
  const txtNgayHan = document.getElementById('form_txt_ngayhan');

  if (cbChuKy) cbChuKy.disabled = !isDen;
  if (txtNgayHan) txtNgayHan.disabled = !isDen;
  if (!isDen && cbChuKy) cbChuKy.value = 'Không hạn';
}

function resetFileFilter() {
  document.getElementById('cb_filter_file_pl').value = '';
  document.getElementById('cb_filter_file_loaivb').value = '';
  document.getElementById('txt_search_file').value = '';
  document.getElementById('txt_file_tu').value = '';
  document.getElementById('txt_file_den').value = '';
  loadFileDocuments();
}

async function loadFileDocuments() {
  const tbody = document.getElementById('tableFileDocsBody');
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="11" style="text-align:center; padding:25px; color:#64748b;">⏳ Đang tải dữ liệu văn bản nội bộ...</td></tr>`;

  const pl = document.getElementById('cb_filter_file_pl')?.value || '';
  const lvb = document.getElementById('cb_filter_file_loaivb')?.value || '';
  const q = document.getElementById('txt_search_file')?.value.trim() || '';
  const fromDate = normalizeDateInput(document.getElementById('txt_file_tu')?.value || '');
  const toDate = normalizeDateInput(document.getElementById('txt_file_den')?.value || '');

  try {
    const params = new URLSearchParams({
      source_type: 'file',
      phan_loai: pl,
      loai_vb: lvb,
      query: q,
      from_date: fromDate,
      to_date: toDate,
      limit: 1000
    });

    const res = await fetch(`/api/documents?${params.toString()}`);
    const data = await res.json();

    if (!data.success) {
      tbody.innerHTML = `<tr><td colspan="11" style="text-align:center; padding:25px; color:#dc2626;">Lỗi khi tải dữ liệu!</td></tr>`;
      return;
    }

    state.file.documents = data.data || [];
    state.file.checkedIds.clear();
    renderFileTable();
    updateFileBatchDeleteButton();
    loadHeaderStats('tab-file');
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="11" style="text-align:center; padding:25px; color:#dc2626;">Lỗi kết nối máy chủ!</td></tr>`;
  }
}

function renderFileTable() {
  const tbody = document.getElementById('tableFileDocsBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (state.file.documents.length === 0) {
    tbody.innerHTML = `<tr><td colspan="11" style="text-align:center; padding:35px; color:#94a3b8;">Không có văn bản nào phù hợp với bộ lọc.</td></tr>`;
    return;
  }

  state.file.documents.forEach((doc) => {
    const tr = document.createElement('tr');
    tr.setAttribute('data-id', doc.id);

    if (state.file.selectedDoc && state.file.selectedDoc.id === doc.id) {
      tr.classList.add('row-selected');
    }

    let plClass = 'pending';
    if (doc.phan_loai === 'Văn bản Đến') plClass = 'doing';
    else if (doc.phan_loai === 'Văn bản Đi') plClass = 'done';

    const soHieu = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || '-';
    const ngayBh = formatDateDisplay(doc.ngay_ban_hanh || doc.ngay_nhan_vb);

    // Liên kết khớp Desktop + Liên kết đồng bộ 5 phân hệ
    const lkCount = countIds(doc.lien_ket);
    const crossCount = doc.cross_links_count || 0;
    let lkParts = [];
    if (lkCount > 0) lkParts.push(`<span style="color:#0284c7; font-weight:700;">🔗 (${lkCount})</span>`);
    if (crossCount > 0) {
      lkParts.push(`<button type="button" class="btn btn-sm" style="padding:1px 6px; font-size:10.5px; background:#e0e7ff; color:#1e40af; border:1px solid #c7d2fe; font-weight:700;" title="Có ${crossCount} mục liên kết đồng bộ theo Số hiệu & Ngày BH" onclick="event.stopPropagation(); openCrossLinksModal({tab:'file', id:${doc.id}, code:'${escapeJs(doc.so_ky_hieu_vb || '')}', date:'${escapeJs(doc.ngay_ban_hanh || doc.ngay_nhan_vb || '')}', title:'${escapeJs(doc.so_ky_hieu_vb || '')}'})">🔗${crossCount} tab</button>`);
    }
    const lkText = lkParts.length > 0 ? lkParts.join(' ') : '-';

    const progress = doc.trang_thai_xu_ly || doc.trang_thai_vb || 'Chưa thực hiện';
    const isDone = (progress === 'Đã thực hiện' || progress === 'Hoàn thành' || progress === 'Đã ban hành');

    const linkedFiles = Array.isArray(doc.cross_files) ? doc.cross_files : [];
    const firstLinked = linkedFiles.length > 0 ? linkedFiles[0] : null;
    let fileBtn = `<span style="color:#cbd5e1;">-</span>`;
    if (doc.file_path) {
      fileBtn = `<button class="btn btn-secondary btn-sm" title="Mở file trên máy tính" onclick="event.stopPropagation(); openLocalFile('${escapeJs(doc.file_path)}')">📂</button>`;
    } else if (firstLinked) {
      fileBtn = `<button class="btn btn-secondary btn-sm" style="background:#dcfce7; color:#15803d; border:1px solid #86efac;" title="Mở file từ mục liên kết (${escapeHtml(firstLinked.from_tab || '')})" onclick="event.stopPropagation(); openLocalFile('${escapeJs(firstLinked.resolved_path || firstLinked.path || '')}', '${escapeJs(firstLinked.web_url || '')}')">🔗📂</button>`;
    }

    const isChecked = state.file.checkedIds.has(doc.id);

    tr.innerHTML = `
      <td style="text-align:center;">
        <input type="checkbox" class="chk-file-row" data-id="${doc.id}" ${isChecked ? 'checked' : ''} />
      </td>
      <td style="text-align:center;"><span class="status-pill ${plClass}" style="font-size:11px;">${escapeHtml(doc.phan_loai || 'Chưa phân loại')}</span></td>
      <td style="text-align:center;">${escapeHtml(doc.loai_vb || 'Công văn')}</td>
      <td style="text-align:center;"><strong>${escapeHtml(soHieu)}</strong></td>
      <td style="text-align:center;">${escapeHtml(ngayBh || '-')}</td>
      <td>${escapeHtml(doc.don_vi_gui || '-')}</td>
      <td>${escapeHtml(doc.don_vi_thuc_hien || '-')}</td>
      <td>${escapeHtml(doc.trich_yeu || '')}</td>
      <td style="text-align:center;">${lkText}</td>
      <td style="text-align:center;"><span class="status-pill ${isDone ? 'done' : 'doing'}" style="font-size:11px;">${escapeHtml(progress)}</span></td>
      <td style="text-align:center;">${fileBtn}</td>
    `;

    const chk = tr.querySelector('.chk-file-row');
    if (chk) {
      chk.addEventListener('change', (e) => {
        e.stopPropagation();
        if (chk.checked) state.file.checkedIds.add(doc.id);
        else state.file.checkedIds.delete(doc.id);
        updateFileBatchDeleteButton();
      });
    }

    tr.addEventListener('click', (e) => {
      if (e.target.tagName !== 'INPUT' && e.target.tagName !== 'BUTTON') {
        selectFileDocRow(doc);
      }
    });

    tr.addEventListener('dblclick', () => {
      if (doc.file_path) {
        openLocalFile(doc.file_path);
      } else if (firstLinked) {
        openLocalFile(firstLinked.resolved_path || firstLinked.path || '', firstLinked.web_url || '');
      } else {
        openDocDetail(doc.id);
      }
    });

    tr.addEventListener('contextmenu', (e) => {
      e.preventDefault();
      selectFileDocRow(doc);
      showFileContextMenu(e.clientX, e.clientY);
    });

    tbody.appendChild(tr);
  });
}

function selectFileDocRow(doc) {
  state.file.selectedDoc = doc;

  document.querySelectorAll('#tableFileDocsBody tr').forEach(tr => {
    tr.classList.toggle('row-selected', tr.getAttribute('data-id') == doc.id);
  });

  document.getElementById('form_file_id').value = doc.id;
  document.getElementById('form_cb_phanloai').value = doc.phan_loai || 'Văn bản Đến';
  document.getElementById('form_cb_loaivb').value = doc.loai_vb || 'Công văn';
  document.getElementById('form_txt_sohieu').value = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || '';
  document.getElementById('form_txt_ngaybh').value = formatDateDisplay(doc.ngay_ban_hanh || doc.ngay_nhan_vb);
  document.getElementById('form_cb_donvi').value = doc.don_vi_gui || '';
  document.getElementById('form_cb_dvth').value = doc.don_vi_thuc_hien || '';

  document.getElementById('form_txt_lienket').value = doc.lien_ket || '';
  const lkCount = countIds(doc.lien_ket);
  document.getElementById('btn_file_link').innerText = `🔗 (${lkCount})`;

  document.getElementById('form_txt_trichyeu').value = doc.trich_yeu || '';
  const cbChuKy = document.getElementById('form_cb_chuky');
  if (cbChuKy) cbChuKy.value = doc.han_xu_ly || 'Không hạn';
  const txtNgayHan = document.getElementById('form_txt_ngayhan');
  if (txtNgayHan) txtNgayHan.value = formatDateDisplay(doc.ngay_han);

  const chkCth = document.getElementById('form_chk_cothoihan');
  if (chkCth) {
    chkCth.checked = (doc.co_thoi_han === 1 || Boolean(doc.co_thoi_han));
  }

  document.getElementById('form_txt_filepath').value = doc.file_path || '';
  const btnFile = document.getElementById('btn_file_choose');
  if (doc.file_path) {
    btnFile.innerText = `📎 Đã đính kèm`;
    btnFile.style.color = '#15803d';
    btnFile.title = doc.file_path;
  } else {
    btnFile.innerText = '📎 Chọn File';
    btnFile.style.color = '';
    btnFile.title = '';
  }

  toggleFileRelatedUi();

  document.getElementById('btn_file_save').disabled = true;
  document.getElementById('btn_file_update').disabled = false;
  document.getElementById('btn_file_delete').disabled = false;

  updateFileBatchDeleteButton();
  document.getElementById('lblStatusSelected').innerText = `Đang chọn VB File: ${doc.so_ky_hieu_vb || '#' + doc.id}`;
}

function resetFileForm() {
  state.file.selectedDoc = null;
  document.querySelectorAll('#tableFileDocsBody tr').forEach(tr => tr.classList.remove('row-selected'));

  document.getElementById('form_file_id').value = '';
  document.getElementById('form_cb_phanloai').value = 'Văn bản Đến';
  document.getElementById('form_cb_loaivb').value = 'Công văn';
  document.getElementById('form_txt_sohieu').value = '';
  document.getElementById('form_txt_ngaybh').value = new Date().toLocaleDateString('vi-VN');
  document.getElementById('form_cb_donvi').value = '';
  document.getElementById('form_cb_dvth').value = '';

  document.getElementById('form_txt_lienket').value = '';
  document.getElementById('btn_file_link').innerText = '🔗 (0)';

  document.getElementById('form_txt_trichyeu').value = '';
  const cbChuKy = document.getElementById('form_cb_chuky');
  if (cbChuKy) cbChuKy.value = 'Không hạn';
  const txtNgayHan = document.getElementById('form_txt_ngayhan');
  if (txtNgayHan) txtNgayHan.value = '';

  const chkCth = document.getElementById('form_chk_cothoihan');
  if (chkCth) chkCth.checked = false;

  document.getElementById('form_txt_filepath').value = '';
  const btnFile = document.getElementById('btn_file_choose');
  btnFile.innerText = '📎 Chọn File';
  btnFile.style.color = '';
  btnFile.title = '';

  toggleFileRelatedUi();

  document.getElementById('btn_file_save').disabled = false;
  document.getElementById('btn_file_update').disabled = true;

  updateFileBatchDeleteButton();
}

function chooseFileForDoc() {
  const current = document.getElementById('form_txt_filepath').value;
  const path = prompt('Nhập đường dẫn đầy đủ của tệp trên máy tính (Ví dụ: C:\\DuLieu\\CongVan_123.pdf):', current || '');
  if (path !== null) {
    document.getElementById('form_txt_filepath').value = path.trim();
    const btn = document.getElementById('btn_file_choose');
    if (path.trim()) {
      btn.innerText = `📎 Đã đính kèm`;
      btn.style.color = '#15803d';
      btn.title = path.trim();
    } else {
      btn.innerText = '📎 Chọn File';
      btn.style.color = '';
      btn.title = '';
    }
  }
}

async function saveFileDocument(isUpdate) {
  const soHieu = document.getElementById('form_txt_sohieu').value.trim();
  const trichYeu = document.getElementById('form_txt_trichyeu').value.trim();

  if (!soHieu) {
    alert('Vui lòng nhập Số ký hiệu văn bản!');
    document.getElementById('form_txt_sohieu').focus();
    return;
  }
  if (!trichYeu) {
    alert('Vui lòng nhập Trích yếu nội dung văn bản!');
    document.getElementById('form_txt_trichyeu').focus();
    return;
  }

  const docId = isUpdate ? parseInt(document.getElementById('form_file_id').value) : null;
  const pl = document.getElementById('form_cb_phanloai').value;

  const payload = {
    id: docId,
    phan_loai: pl,
    loai_vb: document.getElementById('form_cb_loaivb').value.trim() || 'Công văn',
    so_ky_hieu_vb: soHieu,
    so_den: pl === 'Văn bản Đến' ? soHieu : '',
    so_di: pl === 'Văn bản Đi' ? soHieu : '',
    ngay_ban_hanh: normalizeDateInput(document.getElementById('form_txt_ngaybh').value.trim()),
    don_vi_gui: document.getElementById('form_cb_donvi').value.trim(),
    don_vi_thuc_hien: document.getElementById('form_cb_dvth').value.trim(),
    lien_ket: document.getElementById('form_txt_lienket').value.trim(),
    trich_yeu: trichYeu,
    han_xu_ly: document.getElementById('form_cb_chuky')?.value || 'Không hạn',
    ngay_han: normalizeDateInput(document.getElementById('form_txt_ngayhan')?.value?.trim() || ''),
    co_thoi_han: document.getElementById('form_chk_cothoihan')?.checked ? 1 : 0,
    file_path: document.getElementById('form_txt_filepath').value.trim(),
    trang_thai_vb: 'Đang xử lý',
    trang_thai_xu_ly: 'Chưa thực hiện',
    nguon: 'file'
  };

  try {
    const res = await fetch('/api/documents', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const d = await res.json();
    if (d.success) {
      alert(`Đã ${isUpdate ? 'cập nhật' : 'lưu mới'} văn bản thành công!`);
      loadFileDocuments();
      loadHeaderStats();
      loadFilterOptions();
      loadTaskFilterOptions();
      if (!isUpdate) resetFileForm();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (err) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function deleteFileDocument() {
  const checkedIds = Array.from(state.file.checkedIds);

  if (checkedIds.length > 0) {
    const msg = checkedIds.length === 1
      ? `Bạn có chắc chắn muốn xóa văn bản (ID: ${checkedIds[0]}) khỏi cơ sở dữ liệu?`
      : `Bạn có chắc chắn muốn xóa toàn bộ ${checkedIds.length} văn bản đã chọn khỏi cơ sở dữ liệu?`;

    if (!confirm(msg)) return;

    try {
      const res = await fetch('/api/documents/batch-delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: checkedIds })
      });
      const d = await res.json();
      if (d.success) {
        alert(d.message);
        state.file.checkedIds.clear();
        resetFileForm();
        loadFileDocuments();
        loadHeaderStats();
      } else {
        alert('Lỗi: ' + d.message);
      }
    } catch (e) {
      alert('Lỗi kết nối máy chủ!');
    }
  } else {
    const docId = document.getElementById('form_file_id').value;
    if (!docId) {
      alert('Vui lòng chọn ít nhất một văn bản cần xóa!');
      return;
    }
    if (!confirm(`Bạn có chắc chắn muốn xóa văn bản (ID: ${docId}) khỏi cơ sở dữ liệu?`)) return;

    try {
      const res = await fetch(`/api/documents/${docId}`, { method: 'DELETE' });
      const d = await res.json();
      if (d.success) {
        alert('Đã xóa thành công văn bản khỏi hệ thống!');
        resetFileForm();
        loadFileDocuments();
        loadHeaderStats();
      } else {
        alert('Lỗi: ' + d.message);
      }
    } catch (e) {
      alert('Lỗi kết nối máy chủ!');
    }
  }
}

function toggleAllFileCheckboxes(check) {
  const chks = document.querySelectorAll('#tableFileDocsBody .chk-file-row');
  chks.forEach(chk => {
    chk.checked = check;
    const id = parseInt(chk.getAttribute('data-id'));
    if (check) state.file.checkedIds.add(id);
    else state.file.checkedIds.delete(id);
  });
  updateFileBatchDeleteButton();
}

function updateFileBatchDeleteButton() {
  const btnDelete = document.getElementById('btn_file_delete');
  if (!btnDelete) return;

  const count = state.file.checkedIds.size;
  if (count > 0) {
    btnDelete.innerText = `🗑️ XÓA (${count})`;
    btnDelete.disabled = false;
    document.getElementById('lblStatusSelected').innerText = `Đã chọn ${count} văn bản file`;
  } else {
    btnDelete.innerText = '🗑️ XÓA';
    btnDelete.disabled = !state.file.selectedDoc;
  }

  const chkAll = document.getElementById('chkSelectAllFiles');
  if (chkAll) {
    const totalRows = state.file.documents.length;
    chkAll.checked = (totalRows > 0 && count === totalRows);
  }
}

function exportFileCSV() {
  const pl = document.getElementById('cb_filter_file_pl')?.value || '';
  const lvb = document.getElementById('cb_filter_file_loaivb')?.value || '';
  const q = document.getElementById('txt_search_file')?.value.trim() || '';
  const fromDate = normalizeDateInput(document.getElementById('txt_file_tu')?.value || '');
  const toDate = normalizeDateInput(document.getElementById('txt_file_den')?.value || '');

  const params = new URLSearchParams({
    source_type: 'file',
    phan_loai: pl,
    loai_vb: lvb,
    query: q,
    from_date: fromDate,
    to_date: toDate
  });
  window.open(`/api/export/csv?${params.toString()}`, '_blank');
}

// =========================================================================
// 5. TAB 3: 🔔 THEO DÕI VÀ QUẢN LÝ TIẾN ĐỘ THỰC HIỆN CHỈ ĐẠO (GOOGLE SHEET)
// =========================================================================
function initTab4Tasks() {
  const btnFilter = document.getElementById('btn_filter_tasks');
  const statusSelect = document.getElementById('task_filter_status');
  const donviSelect = document.getElementById('task_filter_donvi');
  const vbChiDaoSelect = document.getElementById('task_filter_vb_chidao');
  const txtSearch = document.getElementById('task_txt_search');
  const btnClearTask = document.getElementById('btnClearTaskFilter');

  const btnSave = document.getElementById('btnSaveTienDo');
  const btnNew = document.getElementById('btnNewTask');
  const btnDelete = document.getElementById('btnDeleteTask');
  const btnExport = document.getElementById('btnExportTaskExcel');
  const btnPickVb = document.getElementById('btn_pick_vb_thuchien');

  if (btnFilter) btnFilter.addEventListener('click', loadTasksData);
  if (statusSelect) statusSelect.addEventListener('change', loadTasksData);
  if (donviSelect) donviSelect.addEventListener('change', loadTasksData);
  if (vbChiDaoSelect) vbChiDaoSelect.addEventListener('change', loadTasksData);
  if (txtSearch) {
    txtSearch.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') loadTasksData();
    });
  }

  if (btnClearTask) {
    btnClearTask.addEventListener('click', () => {
      if (statusSelect) statusSelect.value = 'Tất cả Trạng thái';
      if (donviSelect) donviSelect.value = '';
      if (vbChiDaoSelect) vbChiDaoSelect.value = '';
      if (txtSearch) txtSearch.value = '';
      loadTasksData();
    });
  }

  if (btnSave) btnSave.addEventListener('click', saveTienDo);
  if (btnNew) btnNew.addEventListener('click', addNewTask);
  if (btnDelete) btnDelete.addEventListener('click', deleteTask);
  if (btnExport) btnExport.addEventListener('click', exportTasksExcel);
  if (btnPickVb) btnPickVb.addEventListener('click', () => openLinkDocsModal('task_vb_thuchien'));

  // Xử lý chu kỳ & thời hạn
  const selChuKy = document.getElementById('td_chu_ky');
  const inpThoiHan = document.getElementById('td_thoihan');
  const btnPicker = document.getElementById('btn_td_thoihan_picker');
  const datePicker = document.getElementById('td_thoihan_picker');

  if (selChuKy) {
    selChuKy.addEventListener('change', () => {
      const ck = selChuKy.value;
      updateTaskThoiHanUI(ck);
      const cur = inpThoiHan ? inpThoiHan.value.trim() : '';
      if (!inpThoiHan) return;

      if (ck === '01 Lần') {
        if (/hằng|tuần|tháng|quý|năm/i.test(cur)) {
          inpThoiHan.value = '';
        }
      } else if (ck === 'Hằng tuần') {
        if (!cur || !cur.toLowerCase().includes('tuần')) {
          inpThoiHan.value = 'Thứ Sáu hằng tuần';
        }
      } else if (ck === 'Hằng tháng') {
        if (!cur || !cur.toLowerCase().includes('tháng')) {
          inpThoiHan.value = 'Trước ngày 15 hằng tháng';
        }
      } else if (ck === 'Hằng quý') {
        if (!cur || !cur.toLowerCase().includes('quý')) {
          inpThoiHan.value = 'Trước ngày 20 hằng quý';
        }
      } else if (ck === 'Hằng năm') {
        if (!cur || !cur.toLowerCase().includes('năm')) {
          inpThoiHan.value = 'Trước ngày 15/12 hằng năm';
        }
      }
    });
  }

  if (btnPicker && datePicker && inpThoiHan) {
    btnPicker.addEventListener('click', () => {
      if (typeof datePicker.showPicker === 'function') {
        datePicker.showPicker();
      } else {
        datePicker.click();
      }
    });
    datePicker.addEventListener('change', () => {
      if (!datePicker.value) return;
      const parts = datePicker.value.split('-'); // YYYY-MM-DD
      if (parts.length === 3) {
        inpThoiHan.value = `Trước ngày ${parts[2]}/${parts[1]}/${parts[0]}`;
      }
    });
  }

  // Tự động liên kết dữ liệu khi chọn hoặc nhập Văn bản chỉ đạo
  const inpVbChiDao = document.getElementById('td_vb_chidao');
  if (inpVbChiDao) {
    const handleVbChiDaoChange = async () => {
      const val = inpVbChiDao.value.trim();
      if (!val) return;
      try {
        const res = await fetch(`/api/task-document-info?vb=${encodeURIComponent(val)}`);
        const json = await res.json();
        if (json.success && json.data) {
          const doc = json.data;
          const inpNd = document.getElementById('td_noidung');
          const inpDv = document.getElementById('td_donvi');
          const inpTh = document.getElementById('td_thoihan');
          const inpId = document.getElementById('td_vb_chi_dao_id');

          if (inpId) inpId.value = doc.id;
          if (inpNd && (!inpNd.value.trim() || inpNd.dataset.autoFilled === '1')) {
            inpNd.value = doc.trich_yeu || '';
            inpNd.dataset.autoFilled = '1';
          }
          if (inpDv && (!inpDv.value.trim() || inpDv.dataset.autoFilled === '1')) {
            inpDv.value = doc.don_vi_thuc_hien || doc.don_vi_gui || '';
            inpDv.dataset.autoFilled = '1';
          }
          if (inpTh && (!inpTh.value.trim() || inpTh.dataset.autoFilled === '1')) {
            inpTh.value = doc.ngay_han || (doc.han_xu_ly && doc.han_xu_ly !== 'Không hạn' ? doc.han_xu_ly : '');
            inpTh.dataset.autoFilled = '1';
          }
        }
      } catch (err) {
        console.error('Lỗi lấy thông tin liên kết VB chỉ đạo:', err);
      }
    };
    inpVbChiDao.addEventListener('change', handleVbChiDaoChange);
    inpVbChiDao.addEventListener('input', () => {
      // Khi người dùng chọn từ danh sách datalist
      clearTimeout(inpVbChiDao._timer);
      inpVbChiDao._timer = setTimeout(handleVbChiDaoChange, 400);
    });
  }

  if (state.currentUser) loadTaskFilterOptions();
}

async function loadTaskFilterOptions() {
  try {
    const res = await fetch('/api/nhac-viec/options');
    const data = await res.json();
    if (!data.success) return;

    const selDonVi = document.getElementById('task_filter_donvi');
    const dlDonVi = document.getElementById('dl_donvi');
    if (selDonVi && data.don_vi_list) {
      const cur = selDonVi.value;
      selDonVi.innerHTML = '<option value="">Tất cả đơn vị</option>';
      if (dlDonVi) dlDonVi.innerHTML = '';
      data.don_vi_list.forEach(u => {
        const opt = document.createElement('option');
        opt.value = u;
        opt.textContent = u;
        selDonVi.appendChild(opt);
        if (dlDonVi) {
          const dopt = document.createElement('option');
          dopt.value = u;
          dlDonVi.appendChild(dopt);
        }
      });
      selDonVi.value = cur;
    }

    const selVb = document.getElementById('task_filter_vb_chidao');
    const dlVb = document.getElementById('dl_vb_chidao');
    if (selVb && data.vb_chi_dao_list) {
      const cur = selVb.value;
      selVb.innerHTML = '<option value="">Tất cả VB chỉ đạo</option>';
      if (dlVb) dlVb.innerHTML = '';
      data.vb_chi_dao_list.forEach(vb => {
        const opt = document.createElement('option');
        opt.value = vb;
        opt.textContent = vb;
        selVb.appendChild(opt);
        if (dlVb) {
          const dopt = document.createElement('option');
          dopt.value = vb;
          dlVb.appendChild(dopt);
        }
      });
      selVb.value = cur;
    }
  } catch (e) {
    console.error('Lỗi khi tải tùy chọn lọc chỉ đạo:', e);
  }
}

async function loadTasksData() {
  const tbody = document.getElementById('tableTienDoBody');
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:25px; color:#64748b;">⏳ Đang tải dữ liệu tiến độ thực hiện chỉ đạo...</td></tr>`;

  const status = document.getElementById('task_filter_status')?.value || 'Tất cả Trạng thái';
  const donVi = document.getElementById('task_filter_donvi')?.value || '';
  const vbChiDao = document.getElementById('task_filter_vb_chidao')?.value || '';
  const query = document.getElementById('task_txt_search')?.value.trim() || '';

  try {
    const params = new URLSearchParams({
      status: status,
      don_vi: donVi,
      vb_chi_dao: vbChiDao,
      query: query
    });

    const res = await fetch(`/api/nhac-viec?${params.toString()}`);
    const data = await res.json();

    if (!data.success) {
      tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:25px; color:#dc2626;">Lỗi khi tải dữ liệu!</td></tr>`;
      return;
    }

    state.tasks.documents = data.data || [];
    const stats = data.stats || { done: 0, in_term: 0, near_due: 0, overdue: 0, total: 0 };

    // Cập nhật thanh thống kê chân trang
    const elDone = document.getElementById('lbl_stat_done');
    const elInTerm = document.getElementById('lbl_stat_in_term');
    const elNearDue = document.getElementById('lbl_stat_near_due');
    const elOverdue = document.getElementById('lbl_stat_overdue');
    const elTotal = document.getElementById('lbl_stat_total');

    if (elDone) elDone.innerText = `✔️ Hoàn thành: ${stats.done}`;
    if (elInTerm) elInTerm.innerText = `✅ Trong hạn: ${stats.in_term}`;
    if (elNearDue) elNearDue.innerText = `⚠️ Sắp hạn (≤5 ngày): ${stats.near_due}`;
    if (elOverdue) elOverdue.innerText = `⛔ Trễ hạn / Quá hạn: ${stats.overdue}`;
    if (elTotal) elTotal.innerText = `Tổng số: ${stats.total || state.tasks.documents.length} chỉ đạo`;

    renderTasksTable();
    loadHeaderStats('tab-tasks');
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:25px; color:#dc2626;">Lỗi kết nối máy chủ!</td></tr>`;
  }
}

function updateTaskThoiHanUI(ck) {
  const inpTh = document.getElementById('td_thoihan');
  const btnPicker = document.getElementById('btn_td_thoihan_picker');
  if (!inpTh) return;

  if (ck === '01 Lần') {
    inpTh.placeholder = 'Trước ngày (dd/mm/yyyy)... VD: 25/11/2026';
    if (btnPicker) btnPicker.style.display = 'inline-block';
  } else if (ck === 'Hằng tuần') {
    inpTh.placeholder = 'Thứ trong tuần... VD: Thứ Sáu hằng tuần';
    if (btnPicker) btnPicker.style.display = 'none';
  } else if (ck === 'Hằng tháng') {
    inpTh.placeholder = 'Ngày trong tháng... VD: Trước ngày 15 hằng tháng';
    if (btnPicker) btnPicker.style.display = 'none';
  } else if (ck === 'Hằng quý') {
    inpTh.placeholder = 'Ngày trong quý... VD: Trước ngày 20 hằng quý';
    if (btnPicker) btnPicker.style.display = 'none';
  } else if (ck === 'Hằng năm') {
    inpTh.placeholder = 'Ngày tháng trong năm... VD: Trước ngày 15/12 hằng năm';
    if (btnPicker) btnPicker.style.display = 'none';
  }
}

function renderTasksTable() {
  const tbody = document.getElementById('tableTienDoBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  if (state.tasks.documents.length === 0) {
    tbody.innerHTML = `<tr><td colspan="9" style="text-align:center; padding:35px; color:#94a3b8;">Không có nội dung chỉ đạo nào trong phạm vi tìm kiếm này.</td></tr>`;
    return;
  }

  state.tasks.documents.forEach((item, idx) => {
    const tr = document.createElement('tr');
    tr.setAttribute('data-id', item.id);
    tr.style.cursor = 'pointer';

    if (state.tasks.selectedDoc && state.tasks.selectedDoc.id === item.id) {
      tr.classList.add('row-selected');
    }

    const tag = item.tag_canh_bao || '';
    if (tag === 'hoanthanh') tr.classList.add('table-row-hoanthanh');
    else if (tag === 'quahan') tr.classList.add('table-row-quahan');
    else if (tag === 'saphan') tr.classList.add('table-row-saphan');

    const stt = item.stt !== undefined && item.stt !== null ? item.stt : (idx + 1);
    const noiDung = item.noi_dung_chi_dao || '';
    const vbChiDao = item.van_ban_chi_dao || '-';
    const donVi = item.don_vi_duoc_giao || '-';
    const thoiHan = item.han_hien_thi || item.thoi_han || '-';
    const tienDo = item.tien_do || 'Chưa thực hiện';
    const vbThucHien = item.vb_thuc_hien || '';
    const calcStatus = item.trang_thai_tinh_toan || item.trang_thai || 'Trong hạn';
    const ghiChu = item.ghi_chu || '';

    // Style pill cho trạng thái
    let pillStyle = 'background:#e0f2fe; color:#0369a1;';
    if (calcStatus === 'Hoàn thành') {
      pillStyle = 'background:#d4edda; color:#155724;';
    } else if (calcStatus === 'Trễ hạn') {
      pillStyle = 'background:#fee2e2; color:#991b1b;';
    } else if (calcStatus === 'Sắp hạn') {
      pillStyle = 'background:#fef9c3; color:#854d0e;';
    }

    // Style pill cho tiến độ
    let tdStyle = 'background:#f1f5f9; color:#475569;';
    if (tienDo === 'Đã thực hiện') tdStyle = 'background:#dcfce7; color:#166534; font-weight:700;';
    else if (tienDo === 'Đang thực hiện') tdStyle = 'background:#fef3c7; color:#b45309; font-weight:700;';

    // Style hiển thị thời hạn kèm trạng thái ngày còn / trễ hạn
    let thoiHanHtml = escapeHtml(thoiHan);
    if (thoiHan.includes('[Trễ')) {
      thoiHanHtml = `<span style="color:#b91c1c; font-weight:700;">${escapeHtml(thoiHan)}</span>`;
    } else if (thoiHan.includes('[Hôm nay')) {
      thoiHanHtml = `<span style="color:#ea580c; font-weight:700;">${escapeHtml(thoiHan)}</span>`;
    } else if (thoiHan.includes('[Còn')) {
      if (item.tag_canh_bao === 'saphan') {
        thoiHanHtml = `<span style="color:#d97706; font-weight:700;">${escapeHtml(thoiHan)}</span>`;
      } else {
        thoiHanHtml = `<span style="color:#0284c7; font-weight:600;">${escapeHtml(thoiHan)}</span>`;
      }
    } else if (thoiHan.includes('(Đã hoàn thành)')) {
      thoiHanHtml = `<span style="color:#16a34a; font-weight:600;">${escapeHtml(thoiHan)}</span>`;
    }

    const crossCd = item.cross_vb_chidao || { link_count: 0, all_files: [] };
    const crossTh = item.cross_vb_thuchien || { link_count: 0, all_files: [] };

    let vbCdHtml = escapeHtml(vbChiDao);
    if (crossCd.all_files && crossCd.all_files.length > 0) {
      const f0 = crossCd.all_files[0];
      vbCdHtml += ` <button type="button" class="btn btn-sm" style="padding:1px 6px; font-size:10.5px; background:#dcfce7; color:#15803d; border:1px solid #86efac; margin-left:3px;" title="Mở tệp VB chỉ đạo (${escapeHtml(f0.from_tab || '')}: ${escapeHtml(f0.name || '')})" onclick="event.stopPropagation(); openLocalFile('${escapeJs(f0.resolved_path || f0.path || '')}', '${escapeJs(f0.web_url || '')}')">📂</button>`;
    }
    if (crossCd.link_count > 0) {
      vbCdHtml += ` <button type="button" class="btn btn-sm" style="padding:1px 5px; font-size:10.5px; background:#e0e7ff; color:#1e40af; border:1px solid #c7d2fe; margin-left:2px;" title="Xem ${crossCd.link_count} mục liên kết" onclick="event.stopPropagation(); openCrossLinksModal({tab:'tasks', id:${item.id}, title:'${escapeJs(vbChiDao)}'})">🔗${crossCd.link_count}</button>`;
    }

    let vbThHtml = escapeHtml(vbThucHien);
    if (crossTh.all_files && crossTh.all_files.length > 0) {
      const f0 = crossTh.all_files[0];
      vbThHtml += ` <button type="button" class="btn btn-sm" style="padding:1px 6px; font-size:10.5px; background:#dcfce7; color:#15803d; border:1px solid #86efac; margin-left:3px;" title="Mở tệp VB triển khai (${escapeHtml(f0.from_tab || '')}: ${escapeHtml(f0.name || '')})" onclick="event.stopPropagation(); openLocalFile('${escapeJs(f0.resolved_path || f0.path || '')}', '${escapeJs(f0.web_url || '')}')">📂</button>`;
    }
    if (crossTh.link_count > 0) {
      vbThHtml += ` <button type="button" class="btn btn-sm" style="padding:1px 5px; font-size:10.5px; background:#e0e7ff; color:#1e40af; border:1px solid #c7d2fe; margin-left:2px;" title="Xem ${crossTh.link_count} mục liên kết" onclick="event.stopPropagation(); openCrossLinksModal({tab:'tasks', id:${item.id}, title:'${escapeJs(vbChiDao)}'})">🔗${crossTh.link_count}</button>`;
    }

    tr.innerHTML = `
      <td style="text-align:center; font-weight:700; color:#64748b;">${stt}</td>
      <td style="white-space:pre-line; line-height:1.4;">${escapeHtml(noiDung)}</td>
      <td style="text-align:center; font-weight:700; color:#0f3d21;">${vbCdHtml}</td>
      <td>${escapeHtml(donVi)}</td>
      <td style="text-align:center; font-size:12px;">${thoiHanHtml}</td>
      <td style="text-align:center;"><span style="padding:2px 8px; border-radius:10px; font-size:11px; ${tdStyle}">${escapeHtml(tienDo)}</span></td>
      <td style="line-height:1.4;">${vbThHtml}</td>
      <td style="text-align:center;"><span style="padding:3px 9px; border-radius:12px; font-size:11px; font-weight:700; ${pillStyle}">${escapeHtml(calcStatus)}</span></td>
      <td style="color:#64748b; font-style:italic;">${escapeHtml(ghiChu)}</td>
    `;

    tr.addEventListener('click', () => selectTaskRow(item));
    tr.addEventListener('dblclick', () => {
      selectTaskRow(item);
      if (item.vb_chi_dao_id) {
        openDocDetail(item.vb_chi_dao_id);
      } else if (item.vb_thuc_hien_id) {
        openDocDetail(item.vb_thuc_hien_id);
      } else {
        openCrossLinksModal({ tab: 'tasks', id: item.id, title: item.van_ban_chi_dao || item.noi_dung_chi_dao || '' });
      }
    });

    tbody.appendChild(tr);
  });
}

function selectTaskRow(item) {
  state.tasks.selectedDoc = item;

  document.querySelectorAll('#tableTienDoBody tr').forEach(tr => {
    tr.classList.toggle('row-selected', tr.getAttribute('data-id') == item.id);
  });

  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val !== undefined && val !== null ? val : '';
  };

  setVal('td_task_id', item.id);
  setVal('td_stt', item.stt);
  setVal('td_noidung', item.noi_dung_chi_dao);
  setVal('td_vb_chidao', item.van_ban_chi_dao);
  setVal('td_donvi', item.don_vi_duoc_giao);

  // Nhận diện chu kỳ & thời hạn
  const thVal = item.thoi_han || '';
  let ckVal = item.chu_ky || '01 Lần';
  const thL = thVal.toLowerCase();
  if (thL.includes('tuần')) ckVal = 'Hằng tuần';
  else if (thL.includes('tháng') && !/\d{1,2}\/\d{1,2}\/\d{4}/.test(thVal)) ckVal = 'Hằng tháng';
  else if (thL.includes('quý')) ckVal = 'Hằng quý';
  else if (thL.includes('năm') && !/\d{4}/.test(thVal)) ckVal = 'Hằng năm';
  else if (/\d{1,2}\/\d{1,2}\/\d{4}/.test(thVal) || ['1 Lần', '01 Lần', 'Một lần'].includes(ckVal)) ckVal = '01 Lần';

  setVal('td_chu_ky', ckVal);
  updateTaskThoiHanUI(ckVal);
  setVal('td_thoihan', thVal);

  setVal('td_tiendo', item.tien_do || 'Chưa thực hiện');
  setVal('td_vb_thuchien', item.vb_thuc_hien);
  setVal('td_ghichu', item.ghi_chu);
  setVal('td_vb_chi_dao_id', item.vb_chi_dao_id);
  setVal('td_vb_thuc_hien_id', item.vb_thuc_hien_id);

  const statusEl = document.getElementById('lblStatusSelected');
  if (statusEl) {
    statusEl.innerText = `Đang chọn chỉ đạo: #${item.stt} - ${item.van_ban_chi_dao || item.noi_dung_chi_dao.substring(0, 30)}`;
  }
}

function addNewTask() {
  state.tasks.selectedDoc = null;
  document.querySelectorAll('#tableTienDoBody tr').forEach(tr => tr.classList.remove('row-selected'));

  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val;
  };

  setVal('td_task_id', '');
  setVal('td_stt', '');
  setVal('td_noidung', '');
  setVal('td_vb_chidao', '');
  setVal('td_donvi', '');
  setVal('td_chu_ky', '01 Lần');
  updateTaskThoiHanUI('01 Lần');
  setVal('td_thoihan', '');
  setVal('td_tiendo', 'Chưa thực hiện');
  setVal('td_vb_thuchien', '');
  setVal('td_ghichu', '');
  setVal('td_vb_chi_dao_id', '');
  setVal('td_vb_thuc_hien_id', '');

  const statusEl = document.getElementById('lblStatusSelected');
  if (statusEl) statusEl.innerText = 'Đang thêm mới chỉ đạo...';

  const inp = document.getElementById('td_noidung');
  if (inp) inp.focus();
}

async function saveTienDo() {
  const noiDung = document.getElementById('td_noidung')?.value.trim();
  if (!noiDung) {
    alert('Vui lòng nhập nội dung chỉ đạo / nhiệm vụ!');
    document.getElementById('td_noidung')?.focus();
    return;
  }

  const taskId = document.getElementById('td_task_id')?.value;
  const sttVal = document.getElementById('td_stt')?.value;
  const chuKy = document.getElementById('td_chu_ky')?.value || '01 Lần';
  let thoiHan = document.getElementById('td_thoihan')?.value.trim() || '';

  // Chuẩn hóa chuỗi thời hạn nếu người dùng nhập số tắt
  if (thoiHan) {
    if (chuKy === 'Hằng tháng' && /^\d{1,2}$/.test(thoiHan)) {
      thoiHan = `Trước ngày ${thoiHan} hằng tháng`;
    } else if (chuKy === 'Hằng quý' && /^\d{1,2}$/.test(thoiHan)) {
      thoiHan = `Trước ngày ${thoiHan} hằng quý`;
    } else if (chuKy === 'Hằng năm' && /^\d{1,2}[/-]\d{1,2}$/.test(thoiHan)) {
      thoiHan = `Trước ngày ${thoiHan} hằng năm`;
    } else if (chuKy === 'Hằng tuần' && !thoiHan.toLowerCase().includes('tuần')) {
      thoiHan = `${thoiHan} hằng tuần`;
    }
  }

  const payload = {
    id: taskId ? parseInt(taskId) : null,
    stt: sttVal ? parseInt(sttVal) : null,
    noi_dung_chi_dao: noiDung,
    van_ban_chi_dao: document.getElementById('td_vb_chidao')?.value.trim() || '',
    don_vi_duoc_giao: document.getElementById('td_donvi')?.value.trim() || '',
    chu_ky: chuKy,
    thoi_han: thoiHan,
    tien_do: document.getElementById('td_tiendo')?.value || 'Chưa thực hiện',
    vb_thuc_hien: document.getElementById('td_vb_thuchien')?.value.trim() || '',
    ghi_chu: document.getElementById('td_ghichu')?.value.trim() || '',
    vb_chi_dao_id: document.getElementById('td_vb_chi_dao_id')?.value || null,
    vb_thuc_hien_id: document.getElementById('td_vb_thuc_hien_id')?.value || null
  };

  try {
    const res = await fetch('/api/nhac-viec/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const d = await res.json();
    if (d.success) {
      alert('Đã lưu tiến độ thực hiện chỉ đạo thành công!');
      loadTasksData();
      loadTaskFilterOptions();
      loadHeaderStats();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function deleteTask() {
  const taskId = document.getElementById('td_task_id')?.value;
  if (!taskId) {
    alert('Vui lòng chọn một dòng chỉ đạo trong bảng trước khi xóa!');
    return;
  }

  if (!confirm('Bạn có chắc chắn muốn xóa dòng chỉ đạo đang chọn?')) {
    return;
  }

  try {
    const res = await fetch('/api/nhac-viec/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: parseInt(taskId) })
    });
    const d = await res.json();
    if (d.success) {
      alert('Đã xóa nhiệm vụ chỉ đạo thành công!');
      addNewTask();
      loadTasksData();
      loadTaskFilterOptions();
      loadHeaderStats();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

function exportTasksExcel() {
  const status = document.getElementById('task_filter_status')?.value || '';
  const donVi = document.getElementById('task_filter_donvi')?.value || '';
  const vbChiDao = document.getElementById('task_filter_vb_chidao')?.value || '';
  const query = document.getElementById('task_txt_search')?.value.trim() || '';

  const params = new URLSearchParams({
    status: status,
    don_vi: donVi,
    vb_chi_dao: vbChiDao,
    query: query
  });
  window.open(`/api/nhac-viec/export-excel?${params.toString()}`, '_blank');
}

// =========================================================================
// 5. TAB 3: ⚖️ THẨM ĐỊNH VĂN BẢN (DỰ THẢO CÁC PHÒNG NGHIỆP VỤ)
// =========================================================================
function initTabThamDinh() {
  const btnSave = document.getElementById('btnSaveThamDinh');
  const btnNew = document.getElementById('btnNewThamDinh');
  const btnOpenRoundModal = document.getElementById('btnOpenAddRoundModal');
  const btnPushTask = document.getElementById('btnPushThamDinhToTask');
  const btnDelete = document.getElementById('btnDeleteThamDinh');
  const btnReset = document.getElementById('btnResetThamDinhForm');

  const btnFilter = document.getElementById('btnFilterThamDinh');
  const btnResetFilter = document.getElementById('btnResetFilterThamDinh');
  const btnExport = document.getElementById('btnExportExcelThamDinh');

  const btnPickDoc = document.getElementById('btnPickDocForThamDinh');
  const btnPickOfficial = document.getElementById('btnPickOfficialDoc');
  const btnPickDraft = document.getElementById('btnPickDraftDoc');
  const btnOpenDraft = document.getElementById('btnOpenDraftFile');
  const btnOpenOfficial = document.getElementById('btnOpenOfficialFile');
  const btnOpenSource = document.getElementById('btnOpenSourceDocFile');

  // Input listeners
  if (btnSave) btnSave.addEventListener('click', saveThamDinh);
  if (btnNew) btnNew.addEventListener('click', resetThamDinhForm);
  if (btnOpenRoundModal) btnOpenRoundModal.addEventListener('click', () => openAddRoundModal());
  if (btnPushTask) btnPushTask.addEventListener('click', () => pushThamDinhToTask());
  if (btnDelete) btnDelete.addEventListener('click', deleteThamDinh);
  if (btnReset) btnReset.addEventListener('click', resetThamDinhForm);

  if (btnFilter) btnFilter.addEventListener('click', loadThamDinhData);
  if (btnResetFilter) btnResetFilter.addEventListener('click', resetThamDinhFilter);
  if (btnExport) btnExport.addEventListener('click', exportThamDinhExcel);

  if (btnPickDoc) btnPickDoc.addEventListener('click', () => openPickDocSourceModal('source'));
  if (btnPickOfficial) btnPickOfficial.addEventListener('click', () => openPickDocSourceModal('official'));
  if (btnPickDraft) btnPickDraft.addEventListener('click', () => openPickDocSourceModal('draft'));
  const btnMarkIssued = document.getElementById('btnMarkIssued');
  if (btnMarkIssued) {
    btnMarkIssued.addEventListener('click', () => {
      const selTrangThai = document.getElementById('td_trang_thai');
      if (selTrangThai) {
        selTrangThai.value = 'Đã ban hành chính thức';
      }
      toggleThamDinhBanHanhSection();
      openPickDocSourceModal('official');
    });
  }
  if (btnOpenDraft) btnOpenDraft.addEventListener('click', openDraftFile);
  if (btnOpenOfficial) btnOpenOfficial.addEventListener('click', openOfficialFile);
  if (btnOpenSource) btnOpenSource.addEventListener('click', openSourceDocFile);

  // 2 Nút mở popup Ý kiến thẩm định và Tiến trình các vòng
  const btnOpenYKienModal = document.getElementById('btnOpenYKienModal');
  const btnOpenHistoryModal = document.getElementById('btnOpenHistoryModal');
  const btnConfirmYKienModal = document.getElementById('btnConfirmYKienModal');
  const btnRoundModalAddNext = document.getElementById('btnRoundModalAddNext');

  if (btnOpenYKienModal) {
    btnOpenYKienModal.addEventListener('click', () => {
      openModal('modalYKienThamDinh');
    });
  }
  if (btnConfirmYKienModal) {
    btnConfirmYKienModal.addEventListener('click', () => {
      closeModal('modalYKienThamDinh');
      updateThamDinhButtonBadges();
    });
  }
  if (btnOpenHistoryModal) {
    btnOpenHistoryModal.addEventListener('click', () => {
      openModal('modalTienTrinhRounds');
    });
  }
  if (btnRoundModalAddNext) {
    btnRoundModalAddNext.addEventListener('click', () => {
      closeModal('modalTienTrinhRounds');
      openAddRoundModal();
    });
  }

  const selTdTrangThai = document.getElementById('td_trang_thai');
  if (selTdTrangThai) selTdTrangThai.addEventListener('change', toggleThamDinhBanHanhSection);
  toggleThamDinhBanHanhSection();

  const filterKeyword = document.getElementById('td_filter_keyword');
  if (filterKeyword) {
    filterKeyword.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') loadThamDinhData();
    });
  }
  const filterDonVi = document.getElementById('td_filter_don_vi');
  if (filterDonVi) filterDonVi.addEventListener('change', loadThamDinhData);
  const filterTrangThai = document.getElementById('td_filter_trang_thai');
  if (filterTrangThai) filterTrangThai.addEventListener('change', loadThamDinhData);

  // Modal Round
  const formRound = document.getElementById('formThamDinhRound');
  if (formRound) formRound.addEventListener('submit', saveThamDinhRound);

  const roundThaoTac = document.getElementById('round_thao_tac');
  const roundBoxBanHanh = document.getElementById('round_box_ban_hanh');
  if (roundThaoTac && roundBoxBanHanh) {
    roundThaoTac.addEventListener('change', () => {
      const isOfficial = roundThaoTac.value.includes('ban hành');
      roundBoxBanHanh.style.display = isOfficial ? 'block' : 'none';
    });
  }

  // Modal Pick Doc Source
  const btnSearchPick = document.getElementById('btnSearchPickDocs');
  if (btnSearchPick) btnSearchPick.addEventListener('click', searchPickDocs);
  const pickKeyword = document.getElementById('pick_doc_keyword');
  if (pickKeyword) {
    pickKeyword.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') searchPickDocs();
    });
  }
  const pickSourceType = document.getElementById('pick_doc_source_type');
  if (pickSourceType) pickSourceType.addEventListener('change', searchPickDocs);
  const btnConfirmPick = document.getElementById('btnConfirmPickDoc');
  if (btnConfirmPick) btnConfirmPick.addEventListener('click', confirmPickDoc);

  // Load options for units datalist & select
  if (state.currentUser && state.currentUser.username === 'minhhoang') {
    loadThamDinhOptions();
  }
}

async function loadThamDinhOptions() {
  try {
    const res = await fetch('/api/tham-dinh/options');
    const d = await res.json();
    if (d.success) {
      const datalist = document.getElementById('list_td_don_vi');
      const selFilter = document.getElementById('td_filter_don_vi');
      const units = d.all_units || d.don_vi_list || [];
      if (datalist) {
        datalist.innerHTML = units.map(u => `<option value="${escapeHtml(u)}"></option>`).join('');
      }
      if (selFilter && selFilter.options.length <= 1) {
        units.forEach(u => {
          const opt = document.createElement('option');
          opt.value = u;
          opt.innerText = u;
          selFilter.appendChild(opt);
        });
      }
    }
  } catch (e) {
    console.error('Lỗi khi tải options thẩm định:', e);
  }
}

async function loadThamDinhData() {
  const tbody = document.getElementById('tableThamDinhBody');
  if (tbody) {
    tbody.innerHTML = `<tr><td colspan="12" style="text-align:center; padding:25px; color:#64748b;">⏳ Đang tải danh sách hồ sơ thẩm định...</td></tr>`;
  }

  const keyword = document.getElementById('td_filter_keyword')?.value.trim() || '';
  const donVi = document.getElementById('td_filter_don_vi')?.value || '';
  const trangThai = document.getElementById('td_filter_trang_thai')?.value || '';
  const soLan = document.getElementById('td_filter_so_lan')?.value || '';

  try {
    const params = new URLSearchParams({
      query: keyword,
      don_vi: donVi,
      status: trangThai,
      so_lan: soLan,
      limit: 500
    });
    const res = await fetch(`/api/tham-dinh?${params.toString()}`);
    const d = await res.json();
    if (d.success) {
      state.thamDinh.documents = d.documents || [];
      renderThamDinhTable();
      updateThamDinhStats(d.stats || {});
      loadHeaderStats('tab-tham-dinh');
    } else {
      if (tbody) tbody.innerHTML = `<tr><td colspan="12" style="text-align:center; padding:25px; color:#dc2626;">Lỗi tải dữ liệu: ${escapeHtml(d.message)}</td></tr>`;
    }
  } catch (e) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="12" style="text-align:center; padding:25px; color:#dc2626;">Lỗi kết nối máy chủ!</td></tr>`;
  }
}

function updateThamDinhStats(stats) {
  const elDang = document.getElementById('lbl_td_dang');
  const elTra = document.getElementById('lbl_td_datra');
  const elThongQua = document.getElementById('lbl_td_thongqua');
  const elBanHanh = document.getElementById('lbl_td_banhanh');
  const elTotal = document.getElementById('lbl_td_total');

  if (elDang) elDang.innerText = stats.dang_tham_dinh || 0;
  if (elTra) elTra.innerText = stats.da_tra || 0;
  if (elThongQua) elThongQua.innerText = stats.thong_qua || 0;
  if (elBanHanh) elBanHanh.innerText = stats.da_ban_hanh || 0;
  if (elTotal) elTotal.innerText = stats.total || 0;
}

function renderThamDinhTable() {
  const tbody = document.getElementById('tableThamDinhBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  const docs = state.thamDinh.documents;
  if (!docs || docs.length === 0) {
    tbody.innerHTML = `<tr><td colspan="13" style="text-align:center; padding:35px; color:#94a3b8;">Không có hồ sơ thẩm định nào phù hợp với bộ lọc.</td></tr>`;
    return;
  }

  docs.forEach((doc, idx) => {
    const tr = document.createElement('tr');
    tr.setAttribute('data-id', doc.id);

    if (state.thamDinh.selectedDoc && state.thamDinh.selectedDoc.id === doc.id) {
      tr.classList.add('row-selected');
    }

    const st = doc.trang_thai || '';
    let badgeClass = 'doing';
    let badgeText = st;
    if (st.includes('ban hành')) {
      badgeClass = 'done';
    } else if (st.includes('thông qua')) {
      badgeClass = 'done';
    } else if (st.includes('trả')) {
      badgeClass = 'pending';
    }

    const roundPill = `<span class="badge" style="background:#e0f2fe; color:#0369a1; border:1px solid #bae6fd; font-weight:700; font-size:11px; padding:2px 6px; border-radius:4px;">Lần ${doc.so_lan_tham_dinh || 1}</span>`;
    const sourceBadge = doc.nguon_van_ban === 'web'
      ? `<span style="color:#0284c7; font-weight:600;">🌐 Web VBDH</span>`
      : `<span style="color:#15803d; font-weight:600;">📝 File nội bộ</span>`;

    // Files buttons + Liên kết đồng bộ 5 phân hệ
    let fileBtns = [];
    if (doc.file_nguon) {
      fileBtns.push(`<button class="btn btn-secondary btn-sm" title="Mở file dự thảo: ${escapeHtml(doc.file_nguon)}" onclick="event.stopPropagation(); openLocalFile('${escapeJs(doc.file_nguon)}')">📄 Dự thảo</button>`);
    }
    if (doc.file_chinh_thuc) {
      fileBtns.push(`<button class="btn btn-primary btn-sm" title="Mở file chính thức: ${escapeHtml(doc.file_chinh_thuc)}" style="background:#7c3aed; color:white;" onclick="event.stopPropagation(); openLocalFile('${escapeJs(doc.file_chinh_thuc)}')">📑 Đã ký</button>`);
    }
    const crossFiles = Array.isArray(doc.cross_files) ? doc.cross_files : [];
    if (!doc.file_chinh_thuc && crossFiles.length > 0) {
      const cf = crossFiles[0];
      fileBtns.push(`<button class="btn btn-sm" style="background:#dcfce7; color:#15803d; border:1px solid #86efac; font-weight:700;" title="Mở file từ mục liên kết (${escapeHtml(cf.from_tab || '')})" onclick="event.stopPropagation(); openLocalFile('${escapeJs(cf.resolved_path || cf.path || '')}', '${escapeJs(cf.web_url || '')}')">🔗📂 File</button>`);
    }
    const crossCount = doc.cross_links_count || 0;
    if (crossCount > 0) {
      fileBtns.push(`<button class="btn btn-sm" style="background:#e0e7ff; color:#1e40af; border:1px solid #c7d2fe; font-weight:700;" title="Xem ${crossCount} mục liên kết cùng Số hiệu & Ngày BH" onclick="event.stopPropagation(); openCrossLinksModal({tab:'tham_dinh', id:${doc.id}, title:'${escapeJs(doc.so_van_ban_chinh_thuc || doc.ten_van_ban || '')}'})">🔗${crossCount}</button>`);
    }
    const fileHtml = fileBtns.length > 0 ? fileBtns.join(' ') : `<span style="color:#cbd5e1;">-</span>`;

    const officialHtml = doc.so_van_ban_chinh_thuc
      ? `<div style="font-weight:700; color:#1e40af;">${escapeHtml(doc.so_van_ban_chinh_thuc)}</div><div style="font-size:10.5px; color:#64748b;">${formatDateDisplay(doc.ngay_ban_hanh_chinh_thuc)}</div>`
      : `<span style="color:#94a3b8;">Chưa BH</span>`;

    tr.innerHTML = `
      <td style="text-align:center;">${idx + 1}</td>
      <td style="text-align:center; font-weight:700; color:#1e3a8a;">${escapeHtml(doc.ma_ho_so || '-')}</td>
      <td>
        <strong style="color:#0f172a;">${escapeHtml(doc.ten_van_ban || '')}</strong>
        ${doc.so_ky_hieu_nguon ? `<div style="font-size:11px; color:#64748b;">Nguồn: ${escapeHtml(doc.so_ky_hieu_nguon)}</div>` : ''}
      </td>
      <td>${escapeHtml(doc.don_vi_gui || '-')}</td>
      <td>${escapeHtml(doc.chuyen_vien_thu_ly || '-')}</td>
      <td style="text-align:center;">${sourceBadge}</td>
      <td style="text-align:center;">${formatDateDisplay(doc.ngay_gui_lan_dau)}</td>
      <td style="text-align:center;"><span class="status-pill ${badgeClass}" style="font-size:11px;">${escapeHtml(badgeText)}</span></td>
      <td style="text-align:center;">${formatDateDisplay(doc.han_tham_dinh)}</td>
      <td style="text-align:center;">${officialHtml}</td>
      <td style="text-align:center;">${fileHtml}</td>
      <td style="text-align:center;">
        <button class="btn btn-warning btn-sm" title="Cập nhật tiến độ gửi/trả" style="padding:2px 6px; font-size:11px; font-weight:700;" onclick="event.stopPropagation(); openAddRoundModal(${doc.id})">🔄 Tiến độ</button>
        <button class="btn btn-sm" title="Tạo việc theo dõi" style="background:#7c3aed; color:white; padding:2px 6px; font-size:11px; font-weight:700;" onclick="event.stopPropagation(); pushThamDinhToTaskByDocId(${doc.id})">🔔 Nhắc</button>
      </td>
    `;

    tr.addEventListener('click', () => {
      selectThamDinhRow(doc);
    });

    tr.addEventListener('dblclick', () => {
      if (doc.file_nguon) openLocalFile(doc.file_nguon);
      else if (doc.file_chinh_thuc) openLocalFile(doc.file_chinh_thuc);
    });

    tbody.appendChild(tr);
  });
}

function updateThamDinhButtonBadges(doc = null) {
  // 1. Cập nhật nút Dự thảo btnPickDraftDoc
  const btnPickDraft = document.getElementById('btnPickDraftDoc');
  const fDraft = doc ? (doc.file_nguon || '') : (document.getElementById('td_file_nguon')?.value || '');
  if (btnPickDraft) {
    if (fDraft) {
      const fname = fDraft.split('/').pop().split('\\').pop();
      const shortName = fname.length > 14 ? fname.substring(0, 12) + '..' : fname;
      btnPickDraft.innerText = `📄 ${shortName}`;
      btnPickDraft.title = `Tệp dự thảo đã chọn: ${fname}`;
      btnPickDraft.style.background = '#dcfce7';
      btnPickDraft.style.borderColor = '#86efac';
      btnPickDraft.style.color = '#15803d';
    } else {
      btnPickDraft.innerText = '📄 Dự thảo';
      btnPickDraft.title = 'Bấm để chọn tệp dự thảo từ Quản lý văn bản';
      btnPickDraft.style.background = '#1e3a8a';
      btnPickDraft.style.borderColor = '#1e3a8a';
      btnPickDraft.style.color = '#ffffff';
    }
  }

  // 2. Cập nhật nút Ý kiến thẩm định btnOpenYKienModal
  const btnYKien = document.getElementById('btnOpenYKienModal');
  const yKienVal = (doc ? doc.y_kien_tham_dinh : document.getElementById('td_y_kien_tham_dinh')?.value) || '';
  if (btnYKien) {
    if (yKienVal.trim()) {
      btnYKien.innerText = '💬 Ý kiến (Đã có)';
      btnYKien.style.background = '#dbeafe';
      btnYKien.style.borderColor = '#93c5fd';
      btnYKien.style.color = '#1e40af';
    } else {
      btnYKien.innerText = '💬 Ý kiến thẩm định';
      btnYKien.style.background = '#e0f2fe';
      btnYKien.style.borderColor = '#bae6fd';
      btnYKien.style.color = '#0369a1';
    }
  }

  // 3. Cập nhật nút Tiến trình xử lý btnOpenHistoryModal
  const lblCount = document.getElementById('lbl_round_btn_count');
  let roundCount = 0;
  if (doc && doc.lich_su_tham_dinh) {
    try {
      const arr = typeof doc.lich_su_tham_dinh === 'string' ? JSON.parse(doc.lich_su_tham_dinh) : doc.lich_su_tham_dinh;
      roundCount = Array.isArray(arr) ? arr.length : 0;
    } catch (e) {
      roundCount = 0;
    }
  } else {
    const items = document.querySelectorAll('#td_box_rounds_history > div > div');
    roundCount = items.length;
  }
  if (lblCount) {
    lblCount.innerText = roundCount;
  }
  const btnHistory = document.getElementById('btnOpenHistoryModal');
  if (btnHistory) {
    if (roundCount > 0) {
      btnHistory.style.background = '#ffedd5';
      btnHistory.style.borderColor = '#fdba74';
      btnHistory.style.color = '#9a3412';
    } else {
      btnHistory.style.background = '#fef3c7';
      btnHistory.style.borderColor = '#fde68a';
      btnHistory.style.color = '#92400e';
    }
  }
}

function selectThamDinhRow(doc) {
  state.thamDinh.selectedDoc = doc;

  document.querySelectorAll('#tableThamDinhBody tr').forEach(tr => {
    tr.classList.toggle('row-selected', tr.getAttribute('data-id') == doc.id);
  });

  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val || '';
  };

  setVal('td_hs_id', doc.id);
  setVal('td_vb_nguon_id', doc.vb_nguon_id);
  setVal('td_nguon_van_ban', doc.nguon_van_ban);
  setVal('td_ma_ho_so', doc.ma_ho_so);
  setVal('td_ten_van_ban', doc.ten_van_ban);
  setVal('td_don_vi_gui', doc.don_vi_gui);
  setVal('td_so_ky_hieu_nguon', doc.so_ky_hieu_nguon);
  setVal('td_ngay_gui_lan_dau', doc.ngay_gui_lan_dau);
  setVal('td_so_lan_tham_dinh', doc.so_lan_tham_dinh || 1);
  setVal('td_trang_thai', doc.trang_thai || 'Đang thẩm định lần 1');
  setVal('td_han_tham_dinh', doc.han_tham_dinh);
  setVal('td_chuyen_vien_thu_ly', doc.chuyen_vien_thu_ly);
  setVal('td_file_nguon', doc.file_nguon);
  setVal('td_so_van_ban_chinh_thuc', doc.so_van_ban_chinh_thuc);
  setVal('td_ngay_ban_hanh_chinh_thuc', doc.ngay_ban_hanh_chinh_thuc);
  setVal('td_file_chinh_thuc', doc.file_chinh_thuc);
  setVal('td_ghi_chu', doc.ghi_chu);
  setVal('td_y_kien_tham_dinh', doc.y_kien_tham_dinh);

  // Status badge header
  const badgeCurr = document.getElementById('badge_td_status_curr');
  if (badgeCurr) {
    badgeCurr.style.display = 'inline-block';
    badgeCurr.innerText = doc.trang_thai || 'Đang thẩm định';
  }

  // Open file buttons toggle
  const btnSrcFile = document.getElementById('btnOpenSourceDocFile');
  if (btnSrcFile) {
    btnSrcFile.style.display = doc.file_nguon ? 'inline-block' : 'none';
  }

  // Render rounds history timeline
  renderRoundsHistory(doc.lich_su_tham_dinh);

  const lblSelected = document.getElementById('lblStatusSelected');
  if (lblSelected) {
    lblSelected.innerText = `Đang chọn Hồ sơ thẩm định (Số ĐN): ${doc.ma_ho_so} - ${doc.ten_van_ban}`;
  }
  toggleThamDinhBanHanhSection();
  updateThamDinhButtonBadges(doc);
}

function toggleThamDinhBanHanhSection() {
  const st = document.getElementById('td_trang_thai')?.value || '';
  const rowBh = document.getElementById('row_tham_dinh_ban_hanh');
  if (rowBh) {
    if (st.includes('ban hành') || st === 'Đã ban hành chính thức') {
      rowBh.style.display = 'flex';
    } else {
      rowBh.style.display = 'none';
    }
  }
}

function renderRoundsHistory(historyJson) {
  const box = document.getElementById('td_box_rounds_history');
  const lblSummary = document.getElementById('lbl_round_summary');
  if (!box) return;

  let rounds = [];
  try {
    if (typeof historyJson === 'string' && historyJson) {
      rounds = JSON.parse(historyJson);
    } else if (Array.isArray(historyJson)) {
      rounds = historyJson;
    }
  } catch (e) {
    rounds = [];
  }

  if (lblSummary) lblSummary.innerText = `${rounds.length} lượt đã ghi nhận`;
  const lblBtnCount = document.getElementById('lbl_round_btn_count');
  if (lblBtnCount) lblBtnCount.innerText = rounds.length;
  const btnHistory = document.getElementById('btnOpenHistoryModal');
  if (btnHistory) {
    if (rounds.length > 0) {
      btnHistory.style.background = '#ffedd5';
      btnHistory.style.borderColor = '#fdba74';
      btnHistory.style.color = '#9a3412';
    } else {
      btnHistory.style.background = '#fef3c7';
      btnHistory.style.borderColor = '#fde68a';
      btnHistory.style.color = '#92400e';
    }
  }

  if (!rounds || rounds.length === 0) {
    box.innerHTML = `<em style="color:#94a3b8;">Chưa có lịch sử gửi/trả. Bấm nút "🔄 TIẾN ĐỘ TRẢ / GỬI LẠI" để ghi nhận.</em>`;
    return;
  }

  let html = '<div style="display:flex; flex-direction:column; gap:4px;">';
  rounds.forEach((r, idx) => {
    const isRet = (r.thao_tac || '').includes('trả');
    const isPass = (r.thao_tac || '').includes('thông qua') || (r.thao_tac || '').includes('ban hành');
    const color = isPass ? '#15803d' : (isRet ? '#c2410c' : '#1e40af');
    const bg = isPass ? '#dcfce7' : (isRet ? '#ffedd5' : '#eff6ff');

    html += `
      <div style="background:${bg}; border-left:3px solid ${color}; padding:4px 8px; border-radius:2px; font-size:11px;">
        <div style="display:flex; justify-content:space-between; font-weight:700; color:${color};">
          <span>Lần ${r.so_lan || (idx + 1)}: ${escapeHtml(r.thao_tac || '')}</span>
          <span style="font-weight:normal; color:#64748b;">${formatDateDisplay(r.ngay)}</span>
        </div>
        <div style="color:#334155; margin-top:2px;">${escapeHtml(r.y_kien || 'Không có ý kiến')}</div>
        ${r.nguoi_xu_ly ? `<div style="font-size:10px; color:#64748b;">Người xử lý: ${escapeHtml(r.nguoi_xu_ly)}</div>` : ''}
      </div>
    `;
  });
  html += '</div>';
  box.innerHTML = html;
}

function resetThamDinhForm() {
  state.thamDinh.selectedDoc = null;
  document.querySelectorAll('#tableThamDinhBody tr').forEach(tr => tr.classList.remove('row-selected'));

  const fields = ['td_hs_id', 'td_vb_nguon_id', 'td_nguon_van_ban', 'td_ten_van_ban',
    'td_don_vi_gui', 'td_so_ky_hieu_nguon', 'td_han_tham_dinh', 'td_chuyen_vien_thu_ly',
    'td_file_nguon', 'td_so_van_ban_chinh_thuc', 'td_ngay_ban_hanh_chinh_thuc',
    'td_file_chinh_thuc', 'td_ghi_chu', 'td_y_kien_tham_dinh'];

  fields.forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });

  const todayStr = new Date().toISOString().split('T')[0];
  const inpNgay = document.getElementById('td_ngay_gui_lan_dau');
  if (inpNgay) inpNgay.value = todayStr;

  const selSoLan = document.getElementById('td_so_lan_tham_dinh');
  if (selSoLan) selSoLan.value = '1';

  const selTrangThai = document.getElementById('td_trang_thai');
  if (selTrangThai) selTrangThai.value = 'Đang thẩm định lần 1';

  // Sinh số đề nghị mới
  const year = new Date().getFullYear();
  const nextNum = (state.thamDinh.documents.length + 1).toString().padStart(3, '0');
  const inpMa = document.getElementById('td_ma_ho_so');
  if (inpMa) inpMa.value = `ĐN-${year}-${nextNum}`;

  toggleThamDinhBanHanhSection();

  const badgeCurr = document.getElementById('badge_td_status_curr');
  if (badgeCurr) badgeCurr.style.display = 'none';

  const box = document.getElementById('td_box_rounds_history');
  if (box) box.innerHTML = `<em style="color:#94a3b8;">Hồ sơ mới chưa có lịch sử xử lý.</em>`;
  const lblSummary = document.getElementById('lbl_round_summary');
  if (lblSummary) lblSummary.innerText = '0 lượt';

  const btnSrcFile = document.getElementById('btnOpenSourceDocFile');
  if (btnSrcFile) btnSrcFile.style.display = 'none';
  updateThamDinhButtonBadges(null);
}

function resetThamDinhFilter() {
  const kw = document.getElementById('td_filter_keyword');
  if (kw) kw.value = '';
  const dv = document.getElementById('td_filter_don_vi');
  if (dv) dv.value = '';
  const tt = document.getElementById('td_filter_trang_thai');
  if (tt) tt.value = '';
  const sl = document.getElementById('td_filter_so_lan');
  if (sl) sl.value = '';
  loadThamDinhData();
}

async function saveThamDinh() {
  const getVal = id => document.getElementById(id)?.value.trim() || '';

  const tenVb = getVal('td_ten_van_ban');
  if (!tenVb) {
    alert('Vui lòng nhập Tên văn bản / Dự thảo thẩm định!');
    document.getElementById('td_ten_van_ban')?.focus();
    return;
  }

  const donViGui = getVal('td_don_vi_gui');
  if (!donViGui) {
    alert('Vui lòng chọn Phòng / Đơn vị gửi thẩm định!');
    document.getElementById('td_don_vi_gui')?.focus();
    return;
  }

  const payload = {
    id: parseInt(getVal('td_hs_id')) || null,
    ma_ho_so: getVal('td_ma_ho_so'),
    ten_van_ban: tenVb,
    don_vi_gui: donViGui,
    nguon_van_ban: getVal('td_nguon_van_ban') || 'file',
    vb_nguon_id: parseInt(getVal('td_vb_nguon_id')) || null,
    so_ky_hieu_nguon: getVal('td_so_ky_hieu_nguon'),
    file_nguon: getVal('td_file_nguon'),
    loai_file_nguon: getVal('td_file_nguon').endsWith('.pdf') ? 'pdf' : (getVal('td_file_nguon').includes('.doc') ? 'word' : ''),
    ngay_gui_lan_dau: getVal('td_ngay_gui_lan_dau') || new Date().toISOString().split('T')[0],
    so_lan_tham_dinh: parseInt(getVal('td_so_lan_tham_dinh')) || 1,
    trang_thai: getVal('td_trang_thai') || 'Đang thẩm định lần 1',
    chuyen_vien_thu_ly: getVal('td_chuyen_vien_thu_ly'),
    han_tham_dinh: getVal('td_han_tham_dinh'),
    y_kien_tham_dinh: getVal('td_y_kien_tham_dinh'),
    so_van_ban_chinh_thuc: getVal('td_so_van_ban_chinh_thuc'),
    ngay_ban_hanh_chinh_thuc: getVal('td_ngay_ban_hanh_chinh_thuc'),
    file_chinh_thuc: getVal('td_file_chinh_thuc'),
    ghi_chu: getVal('td_ghi_chu')
  };

  try {
    const res = await fetch('/api/tham-dinh/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const d = await res.json();
    if (d.success) {
      alert('Đã lưu hồ sơ thẩm định thành công!');
      await loadThamDinhData();
      if (d.id) {
        const found = state.thamDinh.documents.find(x => x.id === d.id);
        if (found) selectThamDinhRow(found);
      }
    } else {
      alert('Lỗi lưu hồ sơ: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function deleteThamDinh() {
  const idVal = document.getElementById('td_hs_id')?.value;
  if (!idVal) {
    alert('Vui lòng chọn một hồ sơ trong bảng trước khi xóa!');
    return;
  }

  if (!confirm('Bạn có chắc chắn muốn xóa hồ sơ thẩm định này cùng toàn bộ tiến trình xử lý?')) {
    return;
  }

  try {
    const res = await fetch(`/api/tham-dinh/${idVal}`, {
      method: 'DELETE'
    });
    const d = await res.json();
    if (d.success) {
      alert('Đã xóa hồ sơ thẩm định thành công!');
      resetThamDinhForm();
      loadThamDinhData();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

function openAddRoundModal(tdId) {
  const id = tdId || state.thamDinh.selectedDoc?.id || document.getElementById('td_hs_id')?.value;
  if (!id) {
    alert('Vui lòng chọn một hồ sơ thẩm định trong bảng để cập nhật tiến độ!');
    return;
  }

  const doc = state.thamDinh.documents.find(x => x.id == id) || state.thamDinh.selectedDoc;
  document.getElementById('round_td_id').value = id;

  const currentRound = doc ? (doc.so_lan_tham_dinh || 1) : 1;
  const selSoLan = document.getElementById('round_so_lan');
  if (selSoLan) selSoLan.value = currentRound.toString();

  const todayStr = new Date().toISOString().split('T')[0];
  const inpNgay = document.getElementById('round_ngay');
  if (inpNgay) inpNgay.value = todayStr;

  const inpNguoi = document.getElementById('round_nguoi_xu_ly');
  if (inpNguoi) inpNguoi.value = doc ? (doc.chuyen_vien_thu_ly || '') : '';

  const txtYkien = document.getElementById('round_y_kien');
  if (txtYkien) txtYkien.value = '';

  const boxBanHanh = document.getElementById('round_box_ban_hanh');
  if (boxBanHanh) boxBanHanh.style.display = 'none';

  const selThaoTac = document.getElementById('round_thao_tac');
  if (selThaoTac) selThaoTac.value = 'Đã trả yêu cầu chỉnh sửa';

  openModal('modalThamDinhRound');
}

async function saveThamDinhRound(e) {
  e.preventDefault();
  const id = document.getElementById('round_td_id')?.value;
  if (!id) return;

  const thaoTac = document.getElementById('round_thao_tac')?.value || '';
  const payload = {
    so_lan: parseInt(document.getElementById('round_so_lan')?.value) || 1,
    thao_tac: thaoTac,
    ngay: document.getElementById('round_ngay')?.value || new Date().toISOString().split('T')[0],
    nguoi_xu_ly: document.getElementById('round_nguoi_xu_ly')?.value.trim() || '',
    y_kien: document.getElementById('round_y_kien')?.value.trim() || '',
    so_van_ban_chinh_thuc: document.getElementById('round_so_chinh_thuc')?.value.trim() || '',
    ngay_ban_hanh_chinh_thuc: document.getElementById('round_ngay_chinh_thuc')?.value || '',
    file_chinh_thuc: document.getElementById('round_file_chinh_thuc')?.value.trim() || ''
  };

  try {
    const res = await fetch(`/api/tham-dinh/${id}/add-round`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const d = await res.json();
    if (d.success) {
      alert('Đã cập nhật tiến độ thẩm định thành công!');
      closeModal('modalThamDinhRound');
      await loadThamDinhData();
      const updated = state.thamDinh.documents.find(x => x.id == id);
      if (updated) selectThamDinhRow(updated);
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (err) {
    alert('Lỗi kết nối máy chủ!');
  }
}

// Dialog chọn VB nguồn từ Tab 1 hoặc Tab 2 (mode: 'source', 'official', hoặc 'draft')
async function openPickDocSourceModal(targetMode = 'source') {
  state.thamDinh.pickTargetMode = targetMode;
  state.thamDinh.selectedPickDoc = null;

  const modalTitle = document.querySelector('#modalPickDocSource .modal-title');
  const selSrcType = document.getElementById('pick_doc_source_type');
  if (modalTitle) {
    if (targetMode === 'draft') {
      modalTitle.innerText = '🔍 CHỌN TỆP DỰ THẢO TỪ QUẢN LÝ VĂN BẢN (FILE)';
      if (selSrcType) selSrcType.value = 'file';
    } else if (targetMode === 'official') {
      modalTitle.innerText = '🔍 CHỌN VĂN BẢN ĐÃ KÝ CHÍNH THỨC TỪ NGUỒN TRA CỨU';
      if (selSrcType) selSrcType.value = 'all';
    } else {
      modalTitle.innerText = '🔍 CHỌN VĂN BẢN NGUỒN TỪ TRA CỨU VB HOẶC QUẢN LÝ VB';
      if (selSrcType) selSrcType.value = 'all';
    }
  }

  openModal('modalPickDocSource');
  const btnConfirm = document.getElementById('btnConfirmPickDoc');
  if (btnConfirm) btnConfirm.disabled = true;
  const lblInfo = document.getElementById('lblSelectedPickDocInfo');
  if (lblInfo) lblInfo.innerText = 'Chưa chọn văn bản nào';
  await searchPickDocs();
}

async function searchPickDocs() {
  const tbody = document.getElementById('tablePickDocsBody');
  if (tbody) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:20px; color:#64748b;">⏳ Đang tìm văn bản...</td></tr>`;
  }

  const srcType = document.getElementById('pick_doc_source_type')?.value || 'all';
  const query = document.getElementById('pick_doc_keyword')?.value.trim() || '';

  try {
    const params = new URLSearchParams({
      query: query,
      limit: 100
    });
    if (srcType !== 'all') {
      params.append('source_type', srcType);
    }
    const res = await fetch(`/api/documents?${params.toString()}`);
    const d = await res.json();
    if (d.success) {
      state.thamDinh.pickDocs = d.data || d.documents || [];
      renderPickDocsTable();
    } else {
      if (tbody) tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:20px; color:#dc2626;">Lỗi tải dữ liệu.</td></tr>`;
    }
  } catch (e) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:20px; color:#dc2626;">Lỗi kết nối máy chủ!</td></tr>`;
  }
}

function renderPickDocsTable() {
  const tbody = document.getElementById('tablePickDocsBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  const docs = state.thamDinh.pickDocs;
  if (!docs || docs.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; padding:25px; color:#94a3b8;">Không tìm thấy văn bản phù hợp.</td></tr>`;
    return;
  }

  docs.forEach(doc => {
    const tr = document.createElement('tr');
    tr.style.cursor = 'pointer';
    const isChecked = state.thamDinh.selectedPickDoc && state.thamDinh.selectedPickDoc.id === doc.id;
    if (isChecked) tr.classList.add('row-selected');

    const srcLabel = doc.source_type === 'web'
      ? `<span style="color:#0284c7; font-weight:700;">🌐 Web</span>`
      : `<span style="color:#15803d; font-weight:700;">📝 File</span>`;

    const soHieu = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || '-';
    const fileIcon = doc.file_path ? (doc.file_path.endsWith('.pdf') ? '📕 PDF' : '📘 Word') : '-';

    tr.innerHTML = `
      <td style="text-align:center;"><input type="radio" name="radio_pick_doc" ${isChecked ? 'checked' : ''} /></td>
      <td style="text-align:center;">${srcLabel}</td>
      <td style="text-align:center; font-weight:700;">${escapeHtml(soHieu)}</td>
      <td style="text-align:center;">${formatDateDisplay(doc.ngay_ban_hanh || doc.ngay_nhan_vb)}</td>
      <td>${escapeHtml(doc.don_vi_gui || doc.co_quan_ban_hanh || '-')}</td>
      <td>${escapeHtml(doc.trich_yeu || '')}</td>
      <td style="text-align:center;">${fileIcon}</td>
    `;

    tr.addEventListener('click', () => {
      state.thamDinh.selectedPickDoc = doc;
      document.querySelectorAll('#tablePickDocsBody tr').forEach(r => r.classList.remove('row-selected'));
      tr.classList.add('row-selected');
      const rad = tr.querySelector('input[type="radio"]');
      if (rad) rad.checked = true;

      const btnConfirm = document.getElementById('btnConfirmPickDoc');
      if (btnConfirm) btnConfirm.disabled = false;
      const lblInfo = document.getElementById('lblSelectedPickDocInfo');
      if (lblInfo) lblInfo.innerText = `Đã chọn: ${soHieu} - ${doc.trich_yeu?.substring(0, 50)}...`;
    });

    tbody.appendChild(tr);
  });
}

function confirmPickDoc() {
  const doc = state.thamDinh.selectedPickDoc;
  if (!doc) return;

  const soHieu = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || '';
  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val || '';
  };

  if (state.thamDinh.pickTargetMode === 'draft') {
    const fpath = doc.file_du_thao || doc.file_path || doc.file_phat_hanh || '';
    if (fpath) {
      setVal('td_file_nguon', fpath);
      const btnOpenDraft = document.getElementById('btnOpenDraftFile');
      if (btnOpenDraft) btnOpenDraft.style.display = 'inline-block';
    }
    const curTen = document.getElementById('td_ten_van_ban')?.value.trim();
    if (!curTen && doc.trich_yeu) {
      setVal('td_ten_van_ban', doc.trich_yeu);
    }
    const curDv = document.getElementById('td_don_vi_gui')?.value.trim();
    if (!curDv && (doc.don_vi_gui || doc.don_vi_thuc_hien || doc.co_quan_ban_hanh)) {
      setVal('td_don_vi_gui', doc.don_vi_gui || doc.don_vi_thuc_hien || doc.co_quan_ban_hanh);
    }
    const curSkh = document.getElementById('td_so_ky_hieu_nguon')?.value.trim();
    if (!curSkh && soHieu) {
      setVal('td_so_ky_hieu_nguon', soHieu);
    }
    state.thamDinh.vbNguonId = doc.id;
    state.thamDinh.nguonVanBan = 'file';

    closeModal('modalPickDocSource');
    updateThamDinhButtonBadges();
    const lblSelected = document.getElementById('lblStatusSelected');
    if (lblSelected) lblSelected.innerText = `Đã kết nối tệp dự thảo từ Quản lý VB: ${doc.trich_yeu?.substring(0, 40)}...`;
    return;
  }

  if (state.thamDinh.pickTargetMode === 'official') {
    setVal('td_so_van_ban_chinh_thuc', soHieu);
    const ngayBh = doc.ngay_ban_hanh || doc.ngay_nhan_vb || '';
    if (ngayBh) {
      if (ngayBh.includes('/')) {
        const parts = ngayBh.split('/');
        if (parts.length === 3) {
          setVal('td_ngay_ban_hanh_chinh_thuc', `${parts[2]}-${parts[1].padStart(2, '0')}-${parts[0].padStart(2, '0')}`);
        }
      } else {
        setVal('td_ngay_ban_hanh_chinh_thuc', ngayBh.substring(0, 10));
      }
    }
    const fpath = doc.file_path || doc.file_phat_hanh || doc.file_du_thao || '';
    if (fpath) {
      setVal('td_file_chinh_thuc', fpath);
    }
    const selTrangThai = document.getElementById('td_trang_thai');
    if (selTrangThai) selTrangThai.value = 'Đã ban hành chính thức';
    toggleThamDinhBanHanhSection();

    closeModal('modalPickDocSource');
    updateThamDinhButtonBadges();
    const lblSelected = document.getElementById('lblStatusSelected');
    if (lblSelected) lblSelected.innerText = `Đã chọn VB chính thức từ nguồn tra cứu: ${soHieu}`;
    return;
  }

  // Nguồn đến
  setVal('td_vb_nguon_id', doc.id);
  setVal('td_nguon_van_ban', doc.source_type || 'file');
  setVal('td_so_ky_hieu_nguon', soHieu);

  const curTen = document.getElementById('td_ten_van_ban')?.value.trim();
  if (!curTen && doc.trich_yeu) {
    setVal('td_ten_van_ban', doc.trich_yeu);
  }

  const curDv = document.getElementById('td_don_vi_gui')?.value.trim();
  if (!curDv && (doc.don_vi_gui || doc.co_quan_ban_hanh)) {
    setVal('td_don_vi_gui', doc.don_vi_gui || doc.co_quan_ban_hanh);
  }

  if (doc.file_path) {
    setVal('td_file_nguon', doc.file_path);
    const btnSrcFile = document.getElementById('btnOpenSourceDocFile');
    if (btnSrcFile) btnSrcFile.style.display = 'inline-block';
  }

  closeModal('modalPickDocSource');
  const lblSelected = document.getElementById('lblStatusSelected');
  if (lblSelected) lblSelected.innerText = `Đã liên kết văn bản nguồn: ${soHieu}`;
}

// Đẩy hồ sơ thẩm định sang Tab Theo dõi nhắc việc (Tạo mối liên hệ 4 tab)
function pushThamDinhToTaskByDocId(tdId) {
  const doc = state.thamDinh.documents.find(x => x.id === tdId);
  if (doc) pushThamDinhToTask(doc);
}

function pushThamDinhToTask(docInput) {
  const doc = docInput || state.thamDinh.selectedDoc;
  if (!doc) {
    alert('Vui lòng chọn một hồ sơ thẩm định trước khi tạo nhắc việc!');
    return;
  }

  const topTabTasks = document.getElementById('topTabTasks');
  if (topTabTasks) topTabTasks.click();

  addNewTask();

  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val || '';
  };

  const isBanHanh = Boolean(doc.so_van_ban_chinh_thuc);
  const vbCd = isBanHanh ? doc.so_van_ban_chinh_thuc : (doc.so_ky_hieu_nguon || doc.ma_ho_so);
  const nd = isBanHanh
    ? `Tổ chức triển khai thực hiện theo ${doc.so_van_ban_chinh_thuc}: ${doc.ten_van_ban}`
    : `[Thẩm định lần ${doc.so_lan_tham_dinh || 1}] ${doc.ten_van_ban}. Yêu cầu: ${doc.y_kien_tham_dinh || 'Theo dõi tiến độ tiếp thu, chỉnh sửa'}`;

  setVal('td_vb_chidao', vbCd);
  setVal('td_noidung', nd);
  setVal('td_donvi', doc.don_vi_gui || '');
  setVal('td_thoihan', doc.han_tham_dinh || '');
  setVal('td_tiendo', isBanHanh ? 'Đang thực hiện' : 'Chưa thực hiện');
  setVal('td_vb_chi_dao_id', doc.vb_nguon_id || '');

  const inpDv = document.getElementById('td_donvi');
  if (inpDv) inpDv.focus();

  const lblSelected = document.getElementById('lblStatusSelected');
  if (lblSelected) {
    lblSelected.innerText = `Đang tạo theo dõi nhắc việc từ Hồ sơ thẩm định: ${doc.ma_ho_so}`;
  }
}

// Tạo hồ sơ thẩm định trực tiếp từ Tab 1 hoặc Tab 2
function createThamDinhFromDocAction(doc, sourceType) {
  if (!doc) return;

  const topTabThamDinh = document.getElementById('topTabThamDinh');
  if (topTabThamDinh) topTabThamDinh.click();

  resetThamDinhForm();

  const setVal = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.value = val || '';
  };

  const sh = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || '';
  setVal('td_vb_nguon_id', doc.id);
  setVal('td_nguon_van_ban', sourceType);
  setVal('td_so_ky_hieu_nguon', sh);
  setVal('td_ten_van_ban', doc.trich_yeu || '');
  setVal('td_don_vi_gui', doc.don_vi_gui || doc.co_quan_ban_hanh || '');
  setVal('td_file_nguon', doc.file_path || '');
  setVal('td_ngay_gui_lan_dau', normalizeDateInput(doc.ngay_ban_hanh || doc.ngay_nhan_vb) || new Date().toISOString().split('T')[0]);
  setVal('td_so_lan_tham_dinh', '1');
  setVal('td_trang_thai', 'Đang thẩm định lần 1');

  if (doc.file_path) {
    const btnSrc = document.getElementById('btnOpenSourceDocFile');
    if (btnSrc) btnSrc.style.display = 'inline-block';
  }

  const inpTen = document.getElementById('td_ten_van_ban');
  if (inpTen) inpTen.focus();

  document.getElementById('lblStatusSelected').innerText = `Đã nhận thông tin văn bản ${sh} vào Hồ sơ thẩm định mới. Vui lòng kiểm tra và bấm '💾 LƯU HỒ SƠ'.`;
}

function exportThamDinhExcel() {
  const keyword = document.getElementById('td_filter_keyword')?.value.trim() || '';
  const donVi = document.getElementById('td_filter_don_vi')?.value || '';
  const trangThai = document.getElementById('td_filter_trang_thai')?.value || '';
  const soLan = document.getElementById('td_filter_so_lan')?.value || '';

  const params = new URLSearchParams({
    query: keyword,
    don_vi: donVi,
    status: trangThai,
    so_lan: soLan
  });
  window.open(`/api/tham-dinh/export-excel?${params.toString()}`, '_blank');
}

function openDraftFile() {
  const path = document.getElementById('td_file_nguon')?.value.trim();
  if (path) {
    openLocalFile(path);
    return;
  }
  const sel = state.thamDinh.selectedDoc;
  if (sel && Array.isArray(sel.cross_files) && sel.cross_files.length > 0) {
    const cf = sel.cross_files[0];
    openLocalFile(cf.resolved_path || cf.path || '', cf.web_url || '');
    return;
  }
  alert('Chưa có file dự thảo đính kèm!');
}

function openOfficialFile() {
  const path = document.getElementById('td_file_chinh_thuc')?.value.trim();
  if (path) {
    openLocalFile(path);
    return;
  }
  const sel = state.thamDinh.selectedDoc;
  if (sel && Array.isArray(sel.cross_files) && sel.cross_files.length > 0) {
    const cf = sel.cross_files[0];
    openLocalFile(cf.resolved_path || cf.path || '', cf.web_url || '');
    return;
  }
  alert('Chưa có file văn bản chính thức đính kèm!');
}

function openSourceDocFile() {
  const path = document.getElementById('td_file_nguon')?.value.trim();
  if (path) openLocalFile(path);
  else alert('Chưa có file nguồn đính kèm!');
}

// =========================================================================
// 6. TAB 5: 📁 QUÉT THƯ MỤC FILE (DOC_PARSER NỘI BỘ)
// =========================================================================
function initTab5Scanner() {
  const btnAdd = document.getElementById('btnAddScanFolder');
  const btnRemove = document.getElementById('btnRemoveScanFolder');
  const btnStart = document.getElementById('btnStartFolderScan');
  const btnSelectAll = document.getElementById('btnSelectAllPending');
  const btnDeselectAll = document.getElementById('btnDeselectAllPending');
  const btnDeletePending = document.getElementById('btnDeleteSelectedPending');
  const chkAllPending = document.getElementById('chkSelectAllPending');

  if (btnAdd) btnAdd.addEventListener('click', addScanFolder);
  if (btnRemove) btnRemove.addEventListener('click', removeSelectedScanFolder);
  if (btnStart) btnStart.addEventListener('click', triggerFolderScan);

  if (btnSelectAll) btnSelectAll.addEventListener('click', () => toggleAllPendingCheckboxes(true));
  if (btnDeselectAll) btnDeselectAll.addEventListener('click', () => toggleAllPendingCheckboxes(false));
  if (btnDeletePending) btnDeletePending.addEventListener('click', deleteSelectedPendingFiles);
  if (chkAllPending) chkAllPending.addEventListener('change', (e) => toggleAllPendingCheckboxes(e.target.checked));
}

async function loadScanFolders() {
  const container = document.getElementById('scanFoldersList');
  if (!container) return;
  container.innerHTML = '<div style="color:#64748b; padding:4px;">Đang tải danh sách thư mục...</div>';

  try {
    const res = await fetch('/api/folders');
    const data = await res.json();
    container.innerHTML = '';
    state.scanner.folders = data.data || [];
    state.scanner.selectedFolderId = null;

    if (state.scanner.folders.length === 0) {
      container.innerHTML = '<div style="color:#94a3b8; padding:6px; font-style:italic;">Chưa có thư mục nào được thêm. Bấm "Thêm thư mục theo dõi" để thêm.</div>';
      return;
    }

    state.scanner.folders.forEach(f => {
      const div = document.createElement('div');
      div.className = 'scanner-folder-item';
      div.setAttribute('data-id', f.id);
      div.innerHTML = `<span>📁 ${escapeHtml(f.path)}</span>`;
      div.addEventListener('click', () => {
        state.scanner.selectedFolderId = f.id;
        document.querySelectorAll('#scanFoldersList .scanner-folder-item').forEach(el => el.style.background = '#f8fafc');
        div.style.background = '#dbeafe';
      });
      container.appendChild(div);
    });
  } catch (e) {
    container.innerHTML = '<div style="color:#dc2626; padding:4px;">Lỗi tải danh sách thư mục!</div>';
  }
}

async function addScanFolder() {
  const p = prompt('Nhập đường dẫn thư mục chứa văn bản nội bộ cần theo dõi (Ví dụ: D:\\DuLieu\\CongVan):');
  if (!p || !p.trim()) return;

  try {
    const res = await fetch('/api/folders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: p.trim() })
    });
    const d = await res.json();
    if (d.success) {
      loadScanFolders();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function removeSelectedScanFolder() {
  if (!state.scanner.selectedFolderId) {
    alert('Vui lòng nhấp chọn một thư mục trong danh sách để xóa!');
    return;
  }
  if (!confirm('Bạn có chắc muốn ngừng theo dõi thư mục này?')) return;
  try {
    await fetch(`/api/folders/${state.scanner.selectedFolderId}`, { method: 'DELETE' });
    loadScanFolders();
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

async function triggerFolderScan() {
  const btn = document.getElementById('btnStartFolderScan');
  if (btn) {
    btn.disabled = true;
    btn.innerText = '🔄 Đang quét toàn bộ file...';
  }

  try {
    const res = await fetch('/api/folders/scan', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      alert(`Đã quét tổng cộng: ${data.scanned_count} tệp tin.\nThêm mới thành công: ${data.new_count} văn bản vào CSDL!`);
      loadPendingFiles();
      refreshAllData();
    } else {
      alert('Lỗi khi quét: ' + data.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerText = '🔄 BẮT ĐẦU QUÉT TẤT CẢ THƯ MỤC';
    }
  }
}

async function loadPendingFiles() {
  const tbody = document.getElementById('tablePendingFilesBody');
  if (!tbody) return;
  tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:20px; color:#64748b;">Đang tải danh sách chờ phân loại...</td></tr>`;

  try {
    const res = await fetch('/api/documents?phan_loai=Chưa phân loại&source_type=file&limit=500');
    const data = await res.json();
    tbody.innerHTML = '';

    state.scanner.pendingDocs = data.data || [];
    state.scanner.checkedPendingIds.clear();

    if (state.scanner.pendingDocs.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; padding:25px; color:#16a34a; font-size:12px;">✅ Không có tệp nào chờ phân loại! Tất cả tệp đã được xử lý.</td></tr>`;
      return;
    }

    state.scanner.pendingDocs.forEach((doc, idx) => {
      const tr = document.createElement('tr');
      const isChecked = state.scanner.checkedPendingIds.has(doc.id);

      tr.innerHTML = `
        <td style="text-align:center;">
          <input type="checkbox" class="chk-pending-row" data-id="${doc.id}" ${isChecked ? 'checked' : ''} />
        </td>
        <td class="col-stt">${idx + 1}</td>
        <td><strong>${escapeHtml(doc.so_ky_hieu_vb || '-')}</strong></td>
        <td>${escapeHtml(doc.don_vi_gui || '-')}</td>
        <td>${escapeHtml(doc.trich_yeu || '')}</td>
        <td style="font-family:monospace; font-size:11px; word-break:break-all;">${escapeHtml(doc.file_path || '-')}</td>
      `;

      const chk = tr.querySelector('.chk-pending-row');
      if (chk) {
        chk.addEventListener('change', (e) => {
          e.stopPropagation();
          if (chk.checked) state.scanner.checkedPendingIds.add(doc.id);
          else state.scanner.checkedPendingIds.delete(doc.id);
        });
      }

      tr.addEventListener('dblclick', () => {
        if (doc.file_path) openLocalFile(doc.file_path);
      });

      tbody.appendChild(tr);
    });
  } catch (e) {
    console.error(e);
  }
}

function toggleAllPendingCheckboxes(check) {
  const chks = document.querySelectorAll('#tablePendingFilesBody .chk-pending-row');
  chks.forEach(chk => {
    chk.checked = check;
    const id = parseInt(chk.getAttribute('data-id'));
    if (check) state.scanner.checkedPendingIds.add(id);
    else state.scanner.checkedPendingIds.delete(id);
  });
}

async function deleteSelectedPendingFiles() {
  const ids = Array.from(state.scanner.checkedPendingIds);
  if (ids.length === 0) {
    alert('Vui lòng chọn ít nhất một văn bản/file chờ cần xóa!');
    return;
  }

  const msg = ids.length === 1
    ? 'Bạn có chắc chắn muốn xóa văn bản/file chờ đã chọn khỏi danh sách?'
    : `Bạn có chắc chắn muốn xóa ${ids.length} văn bản/file chờ đã chọn khỏi danh sách?`;

  if (!confirm(msg)) return;

  try {
    const res = await fetch('/api/documents/batch-delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ids: ids })
    });
    const d = await res.json();
    if (d.success) {
      alert(`Đã xóa thành công ${ids.length} văn bản/file chờ khỏi danh sách!`);
      state.scanner.checkedPendingIds.clear();
      loadPendingFiles();
      refreshAllData();
    } else {
      alert('Lỗi: ' + d.message);
    }
  } catch (e) {
    alert('Lỗi kết nối máy chủ!');
  }
}

// =========================================================================
// 7. MODAL: LIÊN KẾT VĂN BẢN (MULTI-SELECT CHO TAB 3 VÀ TAB 4)
// =========================================================================
async function openLinkDocsModal(target) {
  state.linkDocs.target = target;
  state.linkDocs.selectedIds.clear();

  let currentVal = '';
  if (target === 'file') {
    currentVal = document.getElementById('form_txt_lienket')?.value || '';
    document.getElementById('modalLinkDocsTitle').innerText = '🔗 CHỌN VĂN BẢN LIÊN KẾT';
  } else if (target === 'task_sp') {
    currentVal = document.getElementById('td_lienket_sp')?.value || '';
    document.getElementById('modalLinkDocsTitle').innerText = '🔗 CHỌN SẢN PHẨM THỰC HIỆN';
  }

  if (currentVal) {
    currentVal.split(',').forEach(x => {
      const s = x.trim();
      if (s) state.linkDocs.selectedIds.add(s);
    });
  }

  const modal = document.getElementById('modalLinkDocs');
  modal.classList.add('active');

  const txtSearch = document.getElementById('txtLinkDocsSearch');
  if (txtSearch) txtSearch.value = '';

  const tbody = document.getElementById('tableLinkDocsBody');
  tbody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:20px; color:#64748b;">⏳ Đang tải danh sách văn bản...</td></tr>`;

  try {
    const res = await fetch('/api/related-documents');
    const data = await res.json();
    if (!data.success) return;
    state.linkDocs.documents = data.data || [];
    renderLinkDocsTable();
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:20px; color:#dc2626;">Lỗi kết nối máy chủ!</td></tr>`;
  }
}

function renderLinkDocsTable() {
  const tbody = document.getElementById('tableLinkDocsBody');
  if (!tbody) return;
  tbody.innerHTML = '';

  const query = (document.getElementById('txtLinkDocsSearch')?.value || '').toLowerCase().trim();

  const filtered = state.linkDocs.documents.filter(d => {
    if (!query) return true;
    const txt = `${d.so_ky_hieu_vb || ''} ${d.so_den || ''} ${d.trich_yeu || ''} ${d.don_vi_gui || ''} ${d.loai_vb || ''}`.toLowerCase();
    return txt.includes(query);
  });

  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" style="text-align:center; padding:20px; color:#94a3b8;">Không có văn bản nào phù hợp.</td></tr>`;
    updateLinkDocsSelectedCount();
    return;
  }

  filtered.forEach(doc => {
    const tr = document.createElement('tr');
    const soHieu = doc.so_ky_hieu_vb || doc.so_den || doc.so_di || `VB #${doc.id}`;
    const isChecked = state.linkDocs.selectedIds.has(soHieu);

    tr.innerHTML = `
      <td style="text-align:center;">
        <input type="checkbox" class="chk-link-doc-row" data-sh="${escapeHtml(soHieu)}" ${isChecked ? 'checked' : ''} />
      </td>
      <td style="text-align:center; font-weight:700;">${escapeHtml(soHieu)}</td>
      <td>${escapeHtml(doc.trich_yeu || '')}</td>
      <td>${escapeHtml(doc.don_vi_gui || '-')}</td>
      <td style="text-align:center;">${escapeHtml(doc.ngay_ban_hanh || '-')}</td>
    `;

    const chk = tr.querySelector('input[type="checkbox"]');
    chk.addEventListener('change', (e) => {
      e.stopPropagation();
      if (chk.checked) state.linkDocs.selectedIds.add(soHieu);
      else state.linkDocs.selectedIds.delete(soHieu);
      updateLinkDocsSelectedCount();
    });

    tr.addEventListener('click', (e) => {
      if (e.target !== chk) {
        chk.checked = !chk.checked;
        if (chk.checked) state.linkDocs.selectedIds.add(soHieu);
        else state.linkDocs.selectedIds.delete(soHieu);
        updateLinkDocsSelectedCount();
      }
    });

    tbody.appendChild(tr);
  });

  updateLinkDocsSelectedCount();
}

function filterLinkDocsTable() {
  renderLinkDocsTable();
}

function toggleAllLinkDocs(check) {
  const query = (document.getElementById('txtLinkDocsSearch')?.value || '').toLowerCase().trim();
  const filtered = state.linkDocs.documents.filter(d => {
    if (!query) return true;
    const txt = `${d.so_ky_hieu_vb || ''} ${d.so_den || ''} ${d.trich_yeu || ''} ${d.don_vi_gui || ''} ${d.loai_vb || ''}`.toLowerCase();
    return txt.includes(query);
  });

  filtered.forEach(d => {
    const soHieu = d.so_ky_hieu_vb || d.so_den || d.so_di || `VB #${d.id}`;
    if (check) state.linkDocs.selectedIds.add(soHieu);
    else state.linkDocs.selectedIds.delete(soHieu);
  });

  renderLinkDocsTable();
}

function updateLinkDocsSelectedCount() {
  const lbl = document.getElementById('lblLinkDocsSelected');
  if (lbl) lbl.innerText = `Đã chọn: ${state.linkDocs.selectedIds.size} văn bản`;
}

function confirmLinkDocsSelection() {
  const items = Array.from(state.linkDocs.selectedIds);
  const idsStr = items.join(', ');
  const count = items.length;

  if (state.linkDocs.target === 'file') {
    const input = document.getElementById('form_txt_lienket');
    if (input) input.value = idsStr;
    const btn = document.getElementById('btn_file_link');
    if (btn) btn.innerText = `🔗 (${count})`;
  } else if (state.linkDocs.target === 'task_sp') {
    const input = document.getElementById('td_lienket_sp');
    if (input) input.value = idsStr;
    const btn = document.getElementById('btn_task_sp');
    if (btn) btn.innerText = `🔗 Chọn VB SP (${count})`;
  } else if (state.linkDocs.target === 'task_vb_thuchien') {
    const input = document.getElementById('td_vb_thuchien');
    if (input && items.length > 0) {
      input.value = idsStr;
    }
  }

  closeModal('modalLinkDocs');
}

// =========================================================================
// 8. MODAL XEM CHI TIẾT VĂN BẢN (KHỚP 100% open_doc_detail_window DESKTOP)
// =========================================================================
async function openDocDetail(docId) {
  try {
    const res = await fetch(`/api/documents/${docId}`);
    const d = await res.json();
    if (!d.success || !d.data) return;
    const doc = d.data;

    const sd = doc.so_den || '-';
    const skh = doc.so_ky_hieu_vb || '-';
    const dm = doc.do_mat || 'Không mật';

    const titleEl = document.getElementById('modalDocDetailTitle');
    if (titleEl) {
      titleEl.innerText = `VĂN BẢN SỐ ĐẾN: ${sd}  -  KÝ HIỆU: ${skh}  [${dm}]`;
    }

    const dmColor = (dm.includes('Tuyệt') ? '#dc2626' : (dm.includes('Tối') ? '#ea580c' : (dm.includes('Mật') && dm !== 'Không mật' ? '#2563eb' : '#0f172a')));
    const st = doc.trang_thai_vb || doc.trang_thai_xu_ly || '-';
    const stColor = st.toLowerCase().includes('hoàn thành') ? '#166534' : '#b45309';

    const fpath = doc.file_path || doc.file_du_thao || doc.file_phat_hanh || '';
    const cross = doc.cross_links || { links: [], all_files: [], has_file: false, link_count: 0 };
    const crossLinks = Array.isArray(cross.links) ? cross.links : [];
    const crossFiles = Array.isArray(cross.all_files) ? cross.all_files : [];
    const firstLinkedFile = crossFiles.length > 0 ? crossFiles[0] : null;

    let crossSectionHtml = '';
    if (crossLinks.length > 0) {
      const itemsHtml = crossLinks.map(lk => {
        const fBtns = (lk.files || []).map(f =>
          `<button type="button" class="btn btn-sm" style="background:#059669; color:white; padding:2px 8px; font-size:11px; font-weight:700;" title="${escapeHtml(f.path || '')}" onclick="openLocalFile('${escapeJs(f.resolved_path || f.path || '')}', '${escapeJs(f.web_url || '')}')">📂 ${escapeHtml(f.label || f.name)}</button>`
        ).join(' ');
        const qpplLink = lk.detail_url
          ? `<a href="${escapeHtml(lk.detail_url)}" target="_blank" class="btn btn-sm" style="background:#e0e7ff; color:#1e40af; padding:2px 8px; font-size:11px; font-weight:700; text-decoration:none;">⚖️ Xem QPPL</a>`
          : '';
        return `
          <div style="background:white; border:1px solid #c7d2fe; border-radius:4px; padding:6px 8px; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
            <div style="flex:1; min-width:220px;">
              <div><span style="background:#e0e7ff; color:#1e40af; padding:1px 6px; border-radius:4px; font-size:10.5px; font-weight:700;">${escapeHtml(lk.tab_label || '')}</span> <strong>${escapeHtml(lk.code || '')}</strong> ${lk.date ? `<span style="color:#64748b;">(${escapeHtml(formatDateDisplay(lk.date))})</span>` : ''}</div>
              <div style="font-size:11.5px; color:#334155; margin-top:2px;">${escapeHtml(lk.title || '')}</div>
              ${lk.sub_info ? `<div style="font-size:10.5px; color:#64748b;">${escapeHtml(lk.sub_info)}</div>` : ''}
            </div>
            <div style="display:flex; gap:4px; flex-wrap:wrap;">${fBtns}${qpplLink}</div>
          </div>`;
      }).join('');

      crossSectionHtml = `
        <div style="font-weight:700; margin-top:10px; margin-bottom:4px; color:#1e3a8a;">🔗 Liên kết đồng bộ giữa các mục cùng Số hiệu & Ngày ban hành (${crossLinks.length}):</div>
        <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:4px; padding:8px; max-height:175px; overflow-y:auto;">
          ${itemsHtml}
        </div>
      `;
    }

    const body = document.getElementById('docDetailBody');
    if (!body) return;

    const hasDeadline = (doc.co_thoi_han === 1 || Boolean(doc.co_thoi_han) || (doc.han_xu_ly && doc.han_xu_ly !== 'Không hạn') || Boolean(doc.ngay_han));

    body.innerHTML = `
      <div style="font-size:12.5px; line-height:1.6;">
        <div style="display:flex; margin-bottom:4px;"><span style="width:140px; font-weight:700; color:#475569;">Độ mật:</span><strong style="color:${dmColor};">${escapeHtml(dm)}</strong></div>
        <div style="display:flex; margin-bottom:4px;"><span style="width:140px; font-weight:700; color:#475569;">Số ký hiệu:</span><span>${escapeHtml(skh)}</span></div>
        <div style="display:flex; margin-bottom:4px;"><span style="width:140px; font-weight:700; color:#475569;">Đơn vị gửi:</span><span>${escapeHtml(doc.don_vi_gui || '-')}</span></div>
        <div style="display:flex; margin-bottom:4px;"><span style="width:140px; font-weight:700; color:#475569;">Ngày nhận / BH:</span><span>${escapeHtml(doc.ngay_nhan_vb || doc.ngay_ban_hanh || '-')}</span></div>
        <div style="display:flex; margin-bottom:4px;"><span style="width:140px; font-weight:700; color:#475569;">Hạn xử lý:</span><span>${escapeHtml(doc.ngay_han || doc.han_xu_ly || 'Không hạn')}</span></div>
        <div style="display:flex; align-items:center; margin-bottom:4px;">
          <span style="width:140px; font-weight:700; color:#475569;">Theo dõi nhắc việc:</span>
          <label style="display:inline-flex; align-items:center; gap:6px; cursor:pointer; background:#fff7ed; border:1px solid #fed7aa; padding:2px 8px; border-radius:4px; font-size:12px; font-weight:700; color:#c2410c;">
            <input type="checkbox" id="chkModalDocDetailCoThoiHan" ${hasDeadline ? 'checked' : ''} style="width:15px; height:15px; cursor:pointer;" />
            <span>⏱️ Đánh dấu Có thời hạn (Đưa vào Bảng theo dõi nhắc việc)</span>
          </label>
        </div>
        <div style="display:flex; margin-bottom:4px;"><span style="width:140px; font-weight:700; color:#475569;">Trạng thái:</span><strong style="color:${stColor};">${escapeHtml(st)}</strong></div>
        <div style="display:flex; margin-bottom:4px;"><span style="width:140px; font-weight:700; color:#475569;">Tài khoản quét:</span><span>${escapeHtml(doc.accounts || '-')}</span></div>
        <div style="display:flex; margin-bottom:8px;"><span style="width:140px; font-weight:700; color:#475569;">Tệp đính kèm:</span><span style="font-family:monospace; font-size:11.5px;">${escapeHtml(fpath || (firstLinkedFile ? `${firstLinkedFile.name} (Từ ${firstLinkedFile.from_tab})` : 'Không có file đính kèm'))}</span></div>

        <div style="font-weight:700; margin-top:8px; margin-bottom:3px; color:#1e293b;">Trích yếu nội dung văn bản:</div>
        <div style="background:#f8fafc; border:1px solid #cbd5e1; border-radius:3px; padding:6px 8px; font-size:12px; line-height:1.45; min-height:55px;">
          ${escapeHtml(doc.trich_yeu || '')}
        </div>

        <div style="font-weight:700; margin-top:8px; margin-bottom:3px; color:#1e293b;">Phương án đề xuất / Cán bộ chỉ đạo & xử lý:</div>
        <div style="background:#f8fafc; border:1px solid #cbd5e1; border-radius:3px; padding:6px 8px; font-size:12px; line-height:1.45; min-height:55px;">
          ${formatPhuongAnDeXuat(doc.phuong_an_de_xuat || doc.y_kien_chi_dao)}
        </div>
        ${crossSectionHtml}
      </div>
    `;

    const chkDetail = document.getElementById('chkModalDocDetailCoThoiHan');
    if (chkDetail) {
      chkDetail.onchange = async (e) => {
        const val = e.target.checked ? 1 : 0;
        try {
          const resToggle = await fetch(`/api/documents/${doc.id}/toggle-co-thoi-han`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ co_thoi_han: val })
          });
          const dToggle = await resToggle.json();
          if (dToggle.success) {
            doc.co_thoi_han = val;
            loadTaskFilterOptions();
            loadFilterOptions();
          }
        } catch (err) {
          console.error('Lỗi toggle thời hạn:', err);
        }
      };
    }

    const btnOpenFile = document.getElementById('btnDetailOpenFile');
    if (btnOpenFile) {
      if (fpath) {
        btnOpenFile.style.display = 'inline-flex';
        btnOpenFile.onclick = () => openLocalFile(fpath);
      } else if (firstLinkedFile) {
        btnOpenFile.style.display = 'inline-flex';
        btnOpenFile.onclick = () => openLocalFile(firstLinkedFile.resolved_path || firstLinkedFile.path || '', firstLinkedFile.web_url || '');
      } else {
        btnOpenFile.style.display = 'none';
      }
    }

    document.getElementById('modalDocDetail').classList.add('active');
  } catch (e) {
    console.error(e);
  }
}

// =========================================================================
// 9. TIỆN ÍCH DỮ LIỆU & HỆ THỐNG
// =========================================================================
async function loadLANInfo() {
  try {
    const res = await fetch('/api/lan-info');
    const data = await res.json();
    const lbl = document.getElementById('lblLanIp');
    if (lbl && data.ip) {
      lbl.innerText = `🌐 Mạng LAN: ${data.ip}:${data.port || 5000}`;
    }
  } catch (e) {
    const lbl = document.getElementById('lblLanIp');
    if (lbl) lbl.innerText = `🌐 Mạng LAN: 127.0.0.1:5000`;
  }
}

async function loadFilterOptions() {
  try {
    const res = await fetch('/api/filter-options');
    const data = await res.json();
    if (!data.success) return;

    // 1. Tài khoản quét (Tab 1 - hiển thị tên tài khoản gọn gàng)
    const selAccWeb = document.getElementById('selAccountWeb');
    if (selAccWeb) {
      selAccWeb.innerHTML = '<option value="">👤 Tất cả tài khoản</option>';
      data.accounts.forEach(a => {
        const opt = document.createElement('option');
        opt.value = a.username;
        opt.innerText = `👤 ${a.username}`;
        selAccWeb.appendChild(opt);
      });
    }

    // 2. Đơn vị gửi (Tab 1)
    const selDonViWeb = document.getElementById('selDonViWeb');
    if (selDonViWeb) {
      selDonViWeb.innerHTML = '<option value="">🏢 Tất cả đơn vị gửi</option>';
      data.don_vi_gui.forEach(dv => {
        const opt = document.createElement('option');
        opt.value = dv;
        opt.innerText = `🏢 ${dv}`;
        selDonViWeb.appendChild(opt);
      });
    }

    // 3. Datalist đơn vị cho Form Tab 3
    const dlDonVi = document.getElementById('datalist_donvi');
    if (dlDonVi) {
      dlDonVi.innerHTML = '';
      data.don_vi_gui.forEach(dv => {
        const opt = document.createElement('option');
        opt.value = dv;
        dlDonVi.appendChild(opt);
      });
    }

    // 4. Datalist đơn vị thực hiện (Phong phú đầy đủ giống Cơ quan ban hành)
    const dlDvth = document.getElementById('datalist_dvth');
    if (dlDvth) {
      dlDvth.innerHTML = '';
      const dvthList = (data.don_vi_thuc_hien && data.don_vi_thuc_hien.length) ? data.don_vi_thuc_hien : data.don_vi_gui;
      dvthList.forEach(u => {
        const opt = document.createElement('option');
        opt.value = u;
        dlDvth.appendChild(opt);
      });
    }

    // 5. Datalist văn bản chỉ đạo (Tab 3)
    const dlVb = document.getElementById('dl_vb_chidao');
    if (dlVb && data.vb_chi_dao_list) {
      dlVb.innerHTML = '';
      data.vb_chi_dao_list.forEach(vb => {
        const opt = document.createElement('option');
        opt.value = vb;
        dlVb.appendChild(opt);
      });
    }
  } catch (e) {
    console.error('Error loading filter options:', e);
  }
}

async function loadLoaiVbOptions() {
  try {
    const res = await fetch('/api/loai-vb-options');
    const data = await res.json();
    if (!data.success) return;

    const cbLoaiVb = document.getElementById('cb_filter_file_loaivb');
    if (cbLoaiVb) {
      cbLoaiVb.innerHTML = '<option value="">Tất cả Loại VB</option>';
      data.data.forEach(lvb => {
        const opt = document.createElement('option');
        opt.value = lvb;
        opt.innerText = lvb;
        cbLoaiVb.appendChild(opt);
      });
    }

    const dlLoaiVb = document.getElementById('datalist_loaivb');
    if (dlLoaiVb) {
      dlLoaiVb.innerHTML = '';
      data.data.forEach(lvb => {
        const opt = document.createElement('option');
        opt.value = lvb;
        dlLoaiVb.appendChild(opt);
      });
    }
  } catch (e) {
    console.error('Error loading loai vb options:', e);
  }
}

async function openLocalFile(filePath, webUrl = '') {
  if (!filePath && !webUrl) {
    alert('Không tìm thấy tệp trên máy tính hoặc đường dẫn không hợp lệ!');
    return;
  }
  if (!filePath && webUrl) {
    window.open(webUrl, '_blank');
    return;
  }
  try {
    const res = await fetch('/api/open-file', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ file_path: filePath })
    });
    const d = await res.json();
    if (!d.success) {
      if (webUrl) {
        window.open(webUrl, '_blank');
      } else {
        alert('Không thể mở tệp: ' + d.message);
      }
    }
  } catch (e) {
    if (webUrl) {
      window.open(webUrl, '_blank');
    } else {
      alert('Lỗi kết nối máy chủ!');
    }
  }
}

async function openCrossLinksModal(opts = {}) {
  const titleEl = document.getElementById('modalCrossLinksTitle');
  const bodyEl = document.getElementById('crossLinksModalBody');
  if (titleEl) {
    titleEl.innerText = `🔗 LIÊN KẾT ĐỒNG BỘ GIỮA CÁC MỤC${opts.title ? ': ' + opts.title : ''}`;
  }
  if (bodyEl) {
    bodyEl.innerHTML = '<div style="text-align:center; padding:24px; color:#64748b;">Đang tìm liên kết cùng Số hiệu & Ngày ban hành trên 5 phân hệ...</div>';
  }
  openModal('modalCrossLinks');

  try {
    const params = new URLSearchParams({
      tab: opts.tab || '',
      id: opts.id || '',
      code: opts.code || '',
      date: opts.date || '',
      allow_fallback: opts.tab === 'tasks' ? '1' : '0'
    });
    const res = await fetch(`/api/cross-links?${params.toString()}`);
    const data = await res.json();
    if (!data.success) {
      if (bodyEl) bodyEl.innerHTML = `<div style="color:#dc2626; padding:16px;">${escapeHtml(data.message || 'Không thể tải liên kết!')}</div>`;
      return;
    }

    const links = data.links || [];
    if (links.length === 0) {
      if (bodyEl) {
        bodyEl.innerHTML = '<div style="text-align:center; padding:28px; color:#64748b;">Chưa tìm thấy văn bản nào khác có cùng Số hiệu (ký hiệu) và Ngày ban hành trên 5 phân hệ.</div>';
      }
      return;
    }

    const html = links.map(lk => {
      const filesHtml = (lk.files && lk.files.length > 0)
        ? lk.files.map(f => `<button type="button" class="btn btn-sm" style="background:#059669; color:white; padding:3px 10px; font-size:11.5px; font-weight:700;" title="${escapeHtml(f.path || '')}" onclick="openLocalFile('${escapeJs(f.resolved_path || f.path || '')}', '${escapeJs(f.web_url || '')}')">📂 ${escapeHtml(f.label || f.name)}</button>`).join(' ')
        : '<span style="color:#94a3b8; font-size:11px;">(Chưa đính kèm tệp)</span>';
      const qpplBtn = lk.detail_url
        ? `<a href="${escapeHtml(lk.detail_url)}" target="_blank" class="btn btn-sm" style="background:#1e3a8a; color:white; padding:3px 10px; font-size:11.5px; font-weight:700; text-decoration:none;">⚖️ Mở VB QPPL</a>`
        : '';
      return `
        <div style="border:1px solid #cbd5e1; border-radius:6px; padding:10px 12px; margin-bottom:8px; background:#f8fafc;">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:4px;">
            <div>
              <span style="background:#e0e7ff; color:#1e40af; padding:2px 8px; border-radius:4px; font-size:11px; font-weight:700;">${escapeHtml(lk.tab_label || '')}</span>
              <strong style="margin-left:6px; color:#0f172a;">${escapeHtml(lk.code || '')}</strong>
              ${lk.date ? `<span style="color:#64748b; font-size:11.5px; margin-left:4px;">(Ngày: ${escapeHtml(formatDateDisplay(lk.date))})</span>` : ''}
            </div>
            <div style="display:flex; gap:6px; flex-wrap:wrap;">${filesHtml}${qpplBtn}</div>
          </div>
          <div style="font-size:12px; color:#1e293b; font-weight:600;">${escapeHtml(lk.title || '')}</div>
          ${lk.sub_info ? `<div style="font-size:11px; color:#64748b; margin-top:2px;">${escapeHtml(lk.sub_info)}</div>` : ''}
        </div>`;
    }).join('');

    if (bodyEl) bodyEl.innerHTML = html;
  } catch (e) {
    if (bodyEl) bodyEl.innerHTML = '<div style="color:#dc2626; padding:16px;">Lỗi kết nối máy chủ khi tải dữ liệu liên kết!</div>';
  }
}

function initModals() {
  document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) {
        overlay.classList.remove('active');
        if (overlay.style.display && overlay.style.display !== 'none') {
          overlay.style.display = '';
        }
      }
    });
  });
}

function openModal(modalId) {
  const m = document.getElementById(modalId);
  if (m) {
    m.style.display = '';
    m.classList.add('active');
  }
}

function closeModal(modalId) {
  const m = document.getElementById(modalId);
  if (m) {
    m.classList.remove('active');
    if (m.style.display && m.style.display !== 'none') {
      m.style.display = '';
    }
  }
}

function formatPhuongAnDeXuat(rawText) {
  if (!rawText) return `<span class="pa-line" style="color:#94a3b8;">Chưa có chỉ đạo</span>`;
  const lines = rawText.split('\n');
  return lines.map(line => {
    line = line.trim();
    if (!line) return '';
    if (line.startsWith('Xin ý kiến:')) {
      return `<div class="pa-line"><span class="pa-xin-y-kien">Xin ý kiến:</span> ${escapeHtml(line.replace('Xin ý kiến:', '').trim())}</div>`;
    } else if (line.startsWith('Chỉ đạo:')) {
      return `<div class="pa-line"><span class="pa-chi-dao">Chỉ đạo:</span> ${escapeHtml(line.replace('Chỉ đạo:', '').trim())}</div>`;
    } else if (line.startsWith('Xử lý:')) {
      return `<div class="pa-line"><span class="pa-xu-ly">Xử lý:</span> ${escapeHtml(line.replace('Xử lý:', '').trim())}</div>`;
    } else if (line.startsWith('Phối hợp:')) {
      return `<div class="pa-line"><span class="pa-phoi-hop">Phối hợp:</span> ${escapeHtml(line.replace('Phối hợp:', '').trim())}</div>`;
    } else if (line.startsWith('Nhận để biết:')) {
      return `<div class="pa-line"><span class="pa-nhan-biet">Nhận để biết:</span> ${escapeHtml(line.replace('Nhận để biết:', '').trim())}</div>`;
    }
    return `<div class="pa-line">${escapeHtml(line)}</div>`;
  }).join('');
}

function formatDateDisplay(dStr) {
  if (!dStr) return '';
  dStr = dStr.toString().trim();
  if (dStr.includes('/')) return dStr;
  const parts = dStr.split('-');
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return dStr;
}

function normalizeDateInput(dStr) {
  if (!dStr) return '';
  dStr = dStr.toString().trim();
  if (dStr.includes('/')) {
    const p = dStr.split('/');
    if (p.length === 3) {
      const d = p[0].padStart(2, '0');
      const m = p[1].padStart(2, '0');
      const y = p[2];
      return `${y}-${m}-${d}`;
    }
  }
  return dStr;
}

function countIds(str) {
  if (!str) return 0;
  return str.toString().split(',').filter(x => x.trim().length > 0).length;
}

function escapeHtml(str) {
  if (!str) return '';
  return str.toString()
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function escapeJs(str) {
  if (!str) return '';
  return str.toString().replace(/\\/g, '\\\\').replace(/'/g, "\\'");
}
