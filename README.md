# Super Mario Odyssey – Bản Việt hóa (Switch 1 & Switch 2 Edition)

Mod Việt hóa **Super Mario Odyssey** dạng LayeredFS, có hai bản:

| Bản | Dành cho | Thư mục trên thẻ SD |
|---|---|---|
| **Switch 1** | Atmosphère | `atmosphere/contents/0100000000010000/romfs/` |
| **Switch 2 Edition** | kaiHEN (LayeredFS) | `kaihen/contents/0400000000010000/romfs/` + `exefs/` |

Tải file zip ở mục **[Releases](../../releases)**.

> **Switch 2 Edition – đã sửa lỗi mất font gốc.** Chữ dùng font có sẵn của máy (màn hình bản đồ…) giờ hiển thị đủ tiếng Việt.
> **Không cần chép thư mục mod font gốc riêng nữa**: mọi thứ nằm trong `exefs` và `romfs` của gói kaiHEN. Nếu trước đây bạn đã chép thư mục đó, có thể xoá đi.

## Hình ảnh

<p align="center">
  <img src="screenshots/splash.jpg" width="49%" alt="Màn hình mở đầu">
  <img src="screenshots/title-menu.jpg" width="49%" alt="Menu chính tiếng Việt">
</p>

Màn hình bản đồ trên Switch 2 Edition, chữ dùng font hệ thống đã có tiếng Việt nhờ `exefs/subsdk9`:

<p align="center">
  <img src="screenshots/map-system-font-1.jpg" width="49%" alt="Bản đồ Bonneton – Cây cầu ngoạn mục">
  <img src="screenshots/map-system-font-2.jpg" width="49%" alt="Bản đồ Bonneton – chú thích bản đồ">
</p>

## Cài đặt

### Switch 1 – Atmosphère
1. Tải `SMO-Vietnamese-Switch1-Atmosphere.zip`.
2. Giải nén vào **gốc thẻ SD** (thư mục `atmosphere` sẽ được gộp).
3. Vào **Cài đặt hệ thống → Hệ thống → Ngôn ngữ**, chọn **English (US)**. Bản dịch thay vào ngôn ngữ USen.

### Switch 2 Edition – kaiHEN
1. Tải `SMO-Vietnamese-Switch2-kaiHEN.zip`.
2. Giải nén vào **gốc thẻ SD** (thư mục `kaihen` sẽ được gộp). Gói gồm `romfs/` (bản dịch + font game) và `exefs/subsdk9` (font hệ thống tiếng Việt), không cần thêm thư mục nào khác.
3. Đặt ngôn ngữ máy/game là **English (US)**.
4. Nếu mod không ăn, mở game một lần rồi xem `sdmc:/kaihen/layeredfs/status.txt`. File đó ghi đúng thư mục ID mà kaiHEN dùng cho game. Nếu khác `0400000000010000`, đổi tên thư mục cho khớp.

> kaiHEN dùng chương trình ID của game trên Switch 2 (tiền tố `01` đổi thành `04`, 3 chữ số cuối đặt `000`). Bố cục thư mục giống Atmosphère.

## Sửa lỗi văn bản (cả hai bản)
- **Ngắt dòng theo văn phong tiếng Việt:** không ngắt giữa từ ghép ("biểu diễn", "năng lượng"…) hay thuật ngữ game ("Mặt trăng năng lượng", tên in màu); không để trợ từ ("nhé!", "đâu.") hay dấu câu rơi xuống đầu dòng; không để một chữ đứng trơ trọi; ưu tiên ngắt sau dấu câu và trước liên từ. Số dòng mỗi khung thoại giữ nguyên, độ rộng dòng đo bằng font thật.
- **Sửa thẻ điều khiển bị hỏng** từ bản dịch cũ: thẻ màu nuốt mất chữ, tên biến trong thẻ bị dịch nhầm ("Moon" → "Mặt "), thẻ kết thúc câu bị cắt dở hoặc mất, ký tự rác U+FFFF, khoảng trắng thừa/thiếu.

## Nội dung bản Switch 2 Edition
- Toàn bộ bản dịch của bản Switch 1 được port sang: 4.853 dòng trong `SystemMessage`, `StageMessage` và `LayoutMessage`. Cấu trúc label của hai bản trùng khớp 100%.
- Dịch thêm `AdditionalMessage`, phần chỉ có trên Switch 2 (GameShare, chơi hai người, đổi nhân vật).
- **Font dựng lại theo định dạng gốc của Switch 2**:
  - Font Việt của bản Switch 1 dùng BNTX bản 4.1.0 với cờ BRTI = 9 và chứa hơn 2.000 ký tự thừa. Bản Switch 2 không nhận được font này.
  - `HeadFont72`, `MessageFont38` và `TitleFont60` được dựng lại trên header gốc của Switch 2 (BNTX 4.0.0, cờ 1). Glyph lấy từ font Việt bản Switch 1, chỉ giữ các ký tự cần dùng, cộng toàn bộ ký tự font gốc có sẵn.
  - Các font khác giữ nguyên bản gốc.
- **Font hệ thống (bản đồ):** sửa lỗi mất font gốc bằng module `exefs/subsdk9`, xem mục *Font hệ thống* bên dưới.

## Build lại từ mã nguồn

Cần Python 3.9+:

```bash
pip install -r requirements.txt
cd tools
python build_release.py <thư_mục_msbt_sw1> <FontData_sw1_viet.szs> <romfs_sw2>/LocalizedData/USen out
```

- `<thư_mục_msbt_sw1>`: các thư mục `SystemMessage/`, `StageMessage/`, `LayoutMessage/` chứa file `.msbt` đã dịch.
- Các file game gốc lấy từ bản dump của chính bạn.
- Lệnh tạo hai file zip trong `out/` và file `line_breaks_report.md` liệt kê mọi câu được ngắt dòng lại (trước/sau).

| File | Chức năng |
|---|---|
| `tools/build_release.py` | Dựng cả hai gói phát hành |
| `tools/fix_vi_text.py` | Sửa thẻ hỏng + ngắt dòng tiếng Việt |
| `tools/vi_linebreaks.txt` | Ngắt dòng đã duyệt tay theo ngữ nghĩa (451 câu thoại) |
| `tools/apply_linebreaks.py` | Áp `vi_linebreaks.txt`, chỉ cho phép đổi chỗ xuống dòng |
| `tools/layout_io.py` | Dạng văn bản để sửa ngắt dòng bằng tay |
| `tools/vi_fixes.py` | Các câu sửa tay (thẻ bị hỏng nặng) |
| `tools/port_text.py` | Port bản dịch Switch 1 sang Switch 2 Edition |
| `tools/build_fonts.py` | Dựng font Việt theo định dạng Switch 2 |
| `tools/additional_vi.py` | Bản dịch `AdditionalMessage` (chỉ có trên Switch 2) |
| `tools/msbt.py` | Đọc/ghi MSBT |
| `tools/ffnt.py` | Đọc/ghi BFFNT + texture BNTX (BC4, block-linear swizzle) |
| `tools/sarc_repack.py` | Đóng gói lại SARC/Yaz0, giữ thứ tự file, hash và alignment gốc |

## Lưu ý
- Đây là mod của người hâm mộ, không liên quan tới Nintendo. Super Mario Odyssey là tài sản của Nintendo.
- Hãy dùng bản game bạn sở hữu hợp pháp.

## Font hệ thống (bản đồ) – Switch 2 Edition

Bản Switch 2 Edition vẽ một số chữ (màn hình bản đồ…) bằng font có sẵn trong máy, qua
`nn::pl::GetBuiltInFontData`; font này không có chữ tiếng Việt. Gói kaiHEN kèm module
`exefs/subsdk9` (mã nguồn trong `exefs_mod/`):

- Khi game khởi động, module đổi con trỏ GOT của `GetBuiltInFontData` trong `main` sang hàm của nó,
  không sửa code game.
- Font Standard được thay bằng `SMO_VI_Scalable.ttf` (M PLUS 1, độ đậm 500, giấy phép SIL OFL 1.1,
  xem `OFL-MPLUS1.txt`); font Standard gốc được đặt vào ô dự phòng cuối cùng.
- Chỉ áp dụng cho `main` có build id `dfc5bb2d13bddab19e37f703dc40dff8`. Với phiên bản khác,
  module tự kiểm tra và không làm gì cả.

Dựng lại: `sh exefs_mod/build.sh` (cần clang, ld.lld, python3 + lz4 + pyelftools).
Kiểm tra trong giả lập: `exefs_mod/test/emu_test.py` (cần unicorn và file `main` của bạn).
