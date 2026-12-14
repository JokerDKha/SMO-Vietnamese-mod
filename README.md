# Super Mario Odyssey – Bản Việt hóa (Switch 1 & Switch 2 Edition)

Mod Việt hóa **Super Mario Odyssey** dạng LayeredFS, có hai bản:

| Bản | Dành cho | Thư mục trên thẻ SD |
|---|---|---|
| **Switch 1** | Atmosphère | `atmosphere/contents/0100000000010000/romfs/` |
| **Switch 2 Edition** | kaiHEN (LayeredFS) | `kaihen/contents/0400000000010000/romfs/` |

Tải file zip ở mục **[Releases](../../releases)**.

## Cài đặt

### Switch 1 – Atmosphère
1. Tải `SMO-Vietnamese-Switch1-Atmosphere.zip`.
2. Giải nén vào **gốc thẻ SD** (thư mục `atmosphere` sẽ được gộp).
3. Vào **Cài đặt hệ thống → Hệ thống → Ngôn ngữ**, chọn **English (US)**. Bản dịch thay vào ngôn ngữ USen.

### Switch 2 Edition – kaiHEN
1. Tải `SMO-Vietnamese-Switch2-kaiHEN.zip`.
2. Giải nén vào **gốc thẻ SD** (thư mục `kaihen` sẽ được gộp).
3. Đặt ngôn ngữ máy/game là **English (US)**.
4. Nếu mod không ăn, mở game một lần rồi xem `sdmc:/kaihen/layeredfs/status.txt`. File đó ghi đúng thư mục ID mà kaiHEN dùng cho game. Nếu khác `0400000000010000`, đổi tên thư mục cho khớp.

> kaiHEN dùng chương trình ID của game trên Switch 2 (tiền tố `01` đổi thành `04`, 3 chữ số cuối đặt `000`). Bố cục thư mục giống Atmosphère.

## Nội dung bản Switch 2 Edition
- Toàn bộ bản dịch của bản Switch 1 được port sang: 4.853 dòng trong `SystemMessage`, `StageMessage` và `LayoutMessage`. Cấu trúc label của hai bản trùng khớp 100%.
- Dịch thêm `AdditionalMessage`, phần chỉ có trên Switch 2 (GameShare, chơi hai người, đổi nhân vật).
- **Font dựng lại theo định dạng gốc của Switch 2**:
  - Font Việt của bản Switch 1 dùng BNTX bản 4.1.0 với cờ BRTI = 9 và chứa hơn 2.000 ký tự thừa. Bản Switch 2 không nhận được font này.
  - `HeadFont72`, `MessageFont38` và `TitleFont60` được dựng lại trên header gốc của Switch 2 (BNTX 4.0.0, cờ 1). Glyph lấy từ font Việt bản Switch 1, chỉ giữ các ký tự cần dùng, cộng toàn bộ ký tự font gốc có sẵn.
  - Các font khác giữ nguyên bản gốc.

## Build lại từ mã nguồn

Cần Python 3.9+:

```bash
pip install -r requirements.txt
cd tools

# 1. Port văn bản: MSBT Việt hóa (Switch 1) -> MessageData của Switch 2 Edition
python port_text.py <thư_mục_msbt_sw1> <romfs_sw2>/LocalizedData/USen/MessageData out/MessageData

# 2. Dựng font Việt theo định dạng Switch 2
python build_fonts.py <FontData_sw1_viet.szs> <romfs_sw2>/LocalizedData/USen/LayoutData/FontData.szs out/MessageData out/FontData.szs
```

`<thư_mục_msbt_sw1>` chứa các thư mục `SystemMessage/`, `StageMessage/`, `LayoutMessage/` với file `.msbt` đã dịch. Các file game gốc lấy từ bản dump của chính bạn.

| File | Chức năng |
|---|---|
| `tools/msbt.py` | Đọc/ghi MSBT (LBL1/TXT2…) |
| `tools/ffnt.py` | Đọc/ghi BFFNT + texture BNTX (BC4, block-linear swizzle) |
| `tools/sarc_repack.py` | Đóng gói lại SARC/Yaz0, giữ thứ tự file, hash và alignment gốc |
| `tools/port_text.py` | Port bản dịch Switch 1 sang Switch 2 Edition |
| `tools/build_fonts.py` | Dựng font Việt theo định dạng Switch 2 |
| `tools/additional_vi.py` | Bản dịch `AdditionalMessage` (chỉ có trên Switch 2) |

## Lưu ý
- Đây là mod của người hâm mộ, không liên quan tới Nintendo. Super Mario Odyssey là tài sản của Nintendo.
- Hãy dùng bản game bạn sở hữu hợp pháp.
