"""
Zero-dependency QR Code (ISO/IEC 18004) generator producing clean standalone SVG.
Supports Byte mode (UTF-8), ECC Level M (with automatic fallback to L for very
long presigned URLs), Versions 1-20, Reed-Solomon GF(256), and optimal 8-mask
selection. Python 3 standard library only.
"""

from __future__ import annotations

from typing import List, Sequence, Tuple

# (ec_codewords_per_block, num_blocks) for Versions 1..20
_ECC_TABLE_M: Tuple[Tuple[int, int], ...] = (
    (10, 1), (16, 1), (26, 1), (18, 2), (24, 2),
    (16, 4), (18, 4), (22, 4), (22, 5), (26, 5),
    (30, 5), (22, 8), (22, 9), (24, 9), (24, 10),
    (28, 10), (28, 11), (26, 13), (26, 14), (26, 16),
)

_ECC_TABLE_L: Tuple[Tuple[int, int], ...] = (
    (7, 1), (10, 1), (15, 1), (20, 1), (26, 1),
    (18, 2), (20, 2), (24, 2), (30, 2), (18, 4),
    (20, 4), (24, 4), (26, 4), (30, 4), (22, 6),
    (24, 6), (28, 6), (30, 6), (28, 7), (28, 8),
)

_ECC_TABLES = {
    "M": (_ECC_TABLE_M, 0),  # format bits 00
    "L": (_ECC_TABLE_L, 1),  # format bits 01
}


class QRError(ValueError):
    """Raised when input cannot be encoded as a QR Code."""


def _num_raw_data_modules(ver: int) -> int:
    result = (16 * ver + 128) * ver + 64
    if ver >= 2:
        num_align = ver // 7 + 2
        result -= (25 * num_align - 10) * num_align - 55
        if ver >= 7:
            result -= 36
    return result


def _num_data_codewords(ver: int, ecc: str) -> int:
    table, _ = _ECC_TABLES[ecc]
    ec_per_block, num_blocks = table[ver - 1]
    return _num_raw_data_modules(ver) // 8 - ec_per_block * num_blocks


def _alignment_positions(ver: int) -> List[int]:
    if ver == 1:
        return []
    num_align = ver // 7 + 2
    step = 26 if ver == 32 else ((ver * 4 + num_align * 2 + 1) // (num_align * 2 - 2)) * 2
    size = ver * 4 + 17
    pos = [6]
    tail = [size - 7 - i * step for i in range(num_align - 2, -1, -1)]
    pos.extend(tail)
    return pos


def _gf_multiply(x: int, y: int) -> int:
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_divisor(degree: int) -> List[int]:
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _gf_multiply(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _gf_multiply(root, 0x02)
    return result


def _rs_remainder(data: Sequence[int], divisor: Sequence[int]) -> List[int]:
    result = [0] * len(divisor)
    for b in data:
        factor = b ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_multiply(coef, factor)
    return result


def _append_bits(val: int, length: int, buf: List[int]) -> None:
    for i in range(length - 1, -1, -1):
        buf.append((val >> i) & 1)


def _choose_version_and_ecc(payload: bytes, preferred_ecc: str = "M") -> Tuple[int, str]:
    order = [preferred_ecc] + ([e for e in ("M", "L") if e != preferred_ecc])
    for ecc in order:
        if ecc not in _ECC_TABLES:
            continue
        for ver in range(1, 21):
            cc_bits = 8 if ver <= 9 else 16
            data_bits = 4 + cc_bits + len(payload) * 8
            cap_bits = _num_data_codewords(ver, ecc) * 8
            if data_bits <= cap_bits:
                return ver, ecc
    raise QRError("內容過長，超過 QR Code 最大容量")


def _encode_data_codewords(payload: bytes, ver: int, ecc: str) -> List[int]:
    cap_bytes = _num_data_codewords(ver, ecc)
    cap_bits = cap_bytes * 8
    bits: List[int] = []

    # Mode indicator: Byte mode = 0100
    _append_bits(0b0100, 4, bits)
    # Character count indicator
    cc_bits = 8 if ver <= 9 else 16
    _append_bits(len(payload), cc_bits, bits)
    # Payload bytes
    for b in payload:
        _append_bits(b, 8, bits)

    # Terminator (up to 4 zero bits)
    _append_bits(0, min(4, cap_bits - len(bits)), bits)
    # Pad to byte boundary
    _append_bits(0, (8 - len(bits) % 8) % 8, bits)

    # Pack into bytes
    codewords = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for j in range(8):
            byte_val = (byte_val << 1) | bits[i + j]
        codewords.append(byte_val)

    # Alternate pad bytes 0xEC, 0x11
    pad = (0xEC, 0x11)
    idx = 0
    while len(codewords) < cap_bytes:
        codewords.append(pad[idx & 1])
        idx += 1
    return codewords


def _interleave_ecc(data_codewords: Sequence[int], ver: int, ecc: str) -> List[int]:
    table, _ = _ECC_TABLES[ecc]
    ec_per_block, num_blocks = table[ver - 1]
    raw_codewords = _num_raw_data_modules(ver) // 8
    num_short_blocks = num_blocks - raw_codewords % num_blocks
    short_block_len = raw_codewords // num_blocks

    blocks: List[List[int]] = []
    divisor = _rs_divisor(ec_per_block)
    k = 0
    for i in range(num_blocks):
        dat_len = short_block_len - ec_per_block + (0 if i < num_short_blocks else 1)
        dat = list(data_codewords[k : k + dat_len])
        k += dat_len
        ec = _rs_remainder(dat, divisor)
        if i < num_short_blocks:
            dat.append(0)  # placeholder for alignment during interleaving
        blocks.append(dat + ec)

    result: List[int] = []
    for i in range(len(blocks[0])):
        for j, blk in enumerate(blocks):
            if i != short_block_len - ec_per_block or j >= num_short_blocks:
                result.append(blk[i])
    return result


class _QRMatrix:
    def __init__(self, ver: int, ecc: str) -> None:
        self.ver = ver
        self.ecc = ecc
        self.size = ver * 4 + 17
        self.modules: List[List[bool]] = [[False] * self.size for _ in range(self.size)]
        self.is_function: List[List[bool]] = [[False] * self.size for _ in range(self.size)]

    def set_func(self, x: int, y: int, is_dark: bool) -> None:
        self.modules[y][x] = is_dark
        self.is_function[y][x] = True

    def draw_function_patterns(self) -> None:
        size = self.size
        # Timing patterns
        for i in range(size):
            self.set_func(6, i, i % 2 == 0)
            self.set_func(i, 6, i % 2 == 0)

        # 3 Finder patterns + 1-module white separators
        self._draw_finder(3, 3)
        self._draw_finder(size - 4, 3)
        self._draw_finder(3, size - 4)

        # Alignment patterns
        align_pos = _alignment_positions(self.ver)
        num_align = len(align_pos)
        for i in range(num_align):
            for j in range(num_align):
                if (i == 0 and j == 0) or (i == 0 and j == num_align - 1) or (i == num_align - 1 and j == 0):
                    continue
                self._draw_alignment(align_pos[i], align_pos[j])

        # Reserve format & version bits (actual bits drawn during mask evaluation)
        self.draw_format_bits(0)
        self._draw_version_bits()

    def _draw_finder(self, cx: int, cy: int) -> None:
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                xx, yy = cx + dx, cy + dy
                if 0 <= xx < self.size and 0 <= yy < self.size:
                    dist = max(abs(dx), abs(dy))
                    self.set_func(xx, yy, dist != 2 and dist != 4)

    def _draw_alignment(self, cx: int, cy: int) -> None:
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                self.set_func(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)

    def draw_format_bits(self, mask: int) -> None:
        _, fmt_ecc = _ECC_TABLES[self.ecc]
        data = (fmt_ecc << 3) | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = ((data << 10) | rem) ^ 0x5412

        # First copy around top-left finder
        for i in range(6):
            self.set_func(8, i, bool((bits >> i) & 1))
        self.set_func(8, 7, bool((bits >> 6) & 1))
        self.set_func(8, 8, bool((bits >> 7) & 1))
        self.set_func(7, 8, bool((bits >> 8) & 1))
        for i in range(9, 15):
            self.set_func(14 - i, 8, bool((bits >> i) & 1))

        # Second copy along bottom-left & top-right finders
        for i in range(8):
            self.set_func(self.size - 1 - i, 8, bool((bits >> i) & 1))
        for i in range(8, 15):
            self.set_func(8, self.size - 15 + i, bool((bits >> i) & 1))
        # Always-dark module
        self.set_func(8, self.size - 8, True)

    def _draw_version_bits(self) -> None:
        if self.ver < 7:
            return
        rem = self.ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = (self.ver << 12) | rem
        for i in range(18):
            bit = bool((bits >> i) & 1)
            a = self.size - 11 + i % 3
            b = i // 3
            self.set_func(a, b, bit)
            self.set_func(b, a, bit)

    def draw_codewords(self, codewords: Sequence[int]) -> None:
        i = 0
        total_bits = len(codewords) * 8
        right = self.size - 1
        while right >= 1:
            if right == 6:
                right = 5
            for vert in range(self.size):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = (self.size - 1 - vert) if upward else vert
                    if not self.is_function[y][x] and i < total_bits:
                        self.modules[y][x] = bool((codewords[i >> 3] >> (7 - (i & 7))) & 1)
                        i += 1
            right -= 2

    def apply_mask(self, mask: int) -> None:
        for y in range(self.size):
            for x in range(self.size):
                if self.is_function[y][x]:
                    continue
                if mask == 0:
                    inv = (x + y) % 2 == 0
                elif mask == 1:
                    inv = y % 2 == 0
                elif mask == 2:
                    inv = x % 3 == 0
                elif mask == 3:
                    inv = (x + y) % 3 == 0
                elif mask == 4:
                    inv = (x // 3 + y // 2) % 2 == 0
                elif mask == 5:
                    inv = (x * y) % 2 + (x * y) % 3 == 0
                elif mask == 6:
                    inv = ((x * y) % 2 + (x * y) % 3) % 2 == 0
                else:
                    inv = ((x + y) % 2 + (x * y) % 3) % 2 == 0
                if inv:
                    self.modules[y][x] = not self.modules[y][x]

    def penalty_score(self) -> int:
        size = self.size
        result = 0

        # Rule 1 & Rule 3: horizontal runs and finder-like patterns
        for y in range(size):
            run_color = False
            run_x = 0
            run_history = [0] * 7
            for x in range(size):
                if self.modules[y][x] == run_color:
                    run_x += 1
                    if run_x == 5:
                        result += 3
                    elif run_x > 5:
                        result += 1
                else:
                    self._add_history(run_x, run_history)
                    if not run_color:
                        result += self._count_finder_penalty(run_history) * 40
                    run_color = self.modules[y][x]
                    run_x = 1
            result += self._terminate_finder_penalty(run_color, run_x, run_history) * 40

        # Rule 1 & Rule 3: vertical runs and finder-like patterns
        for x in range(size):
            run_color = False
            run_y = 0
            run_history = [0] * 7
            for y in range(size):
                if self.modules[y][x] == run_color:
                    run_y += 1
                    if run_y == 5:
                        result += 3
                    elif run_y > 5:
                        result += 1
                else:
                    self._add_history(run_y, run_history)
                    if not run_color:
                        result += self._count_finder_penalty(run_history) * 40
                    run_color = self.modules[y][x]
                    run_y = 1
            result += self._terminate_finder_penalty(run_color, run_y, run_history) * 40

        # Rule 2: 2x2 blocks of same color
        for y in range(size - 1):
            row0 = self.modules[y]
            row1 = self.modules[y + 1]
            for x in range(size - 1):
                color = row0[x]
                if color == row0[x + 1] == row1[x] == row1[x + 1]:
                    result += 3

        # Rule 4: balance of dark and light modules
        dark = sum(row.count(True) for row in self.modules)
        total = size * size
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        result += max(0, k) * 10
        return result

    def _add_history(self, current_run: int, history: List[int]) -> None:
        if history[0] == 0:
            current_run += self.size
        history.pop()
        history.insert(0, current_run)

    def _count_finder_penalty(self, history: Sequence[int]) -> int:
        n = history[1]
        if n <= 0:
            return 0
        core = (
            history[2] == n
            and history[3] == n * 3
            and history[4] == n
            and history[5] == n
        )
        return int(core and history[0] >= n * 4 and history[6] >= n) + int(
            core and history[6] >= n * 4 and history[0] >= n
        )

    def _terminate_finder_penalty(self, run_color: bool, run_len: int, history: List[int]) -> int:
        if run_color:
            self._add_history(run_len, history)
            run_len = 0
        run_len += self.size
        self._add_history(run_len, history)
        return self._count_finder_penalty(history)


def encode_qr_matrix(text: str, ecc: str = "M") -> List[List[bool]]:
    """Encode a UTF-8 string into a square boolean matrix (True = dark module)."""
    if not text:
        raise QRError("QR Code 內容不可為空")
    payload = text.encode("utf-8")
    ver, chosen_ecc = _choose_version_and_ecc(payload, preferred_ecc=ecc)
    data_cw = _encode_data_codewords(payload, ver, chosen_ecc)
    all_cw = _interleave_ecc(data_cw, ver, chosen_ecc)

    qr = _QRMatrix(ver, chosen_ecc)
    qr.draw_function_patterns()
    qr.draw_codewords(all_cw)

    best_mask = 0
    best_penalty = 1 << 30
    for mask in range(8):
        qr.apply_mask(mask)
        qr.draw_format_bits(mask)
        penalty = qr.penalty_score()
        if penalty < best_penalty:
            best_mask = mask
            best_penalty = penalty
        qr.apply_mask(mask)  # unapply

    qr.apply_mask(best_mask)
    qr.draw_format_bits(best_mask)
    return qr.modules


def render_qr_svg(
    text: str,
    *,
    border: int = 4,
    dark_color: str = "#111815",
    light_color: str = "#ffffff",
    ecc: str = "M",
) -> str:
    """Render a UTF-8 string as a crisp single-path standalone SVG QR Code."""
    matrix = encode_qr_matrix(text, ecc=ecc)
    size = len(matrix)
    dim = size + border * 2

    # Merge contiguous horizontal dark runs per row into a single compact path
    parts: List[str] = []
    for y, row in enumerate(matrix):
        x = 0
        while x < size:
            if not row[x]:
                x += 1
                continue
            start = x
            while x < size and row[x]:
                x += 1
            w = x - start
            parts.append(f"M{start + border},{y + border}h{w}v1h-{w}z")
    path_d = "".join(parts)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dim} {dim}" '
        f'shape-rendering="crispEdges" role="img" aria-label="QR Code">'
        f'<rect width="{dim}" height="{dim}" fill="{light_color}"/>'
        f'<path d="{path_d}" fill="{dark_color}"/>'
        f"</svg>"
    )
