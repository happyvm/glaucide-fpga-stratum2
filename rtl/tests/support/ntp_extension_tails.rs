// SPDX-License-Identifier: Apache-2.0
// Bytes after the 48-byte header. All cases lack an intentional MAC.
pub fn valid(mut tail: &[u8]) -> bool {
    while !tail.is_empty() {
        let Some(length) = tail.get(2..4) else { return false; };
        let len = usize::from(u16::from_be_bytes(length.try_into().unwrap()));
        if len < 16 || len > tail.len() || len % 4 != 0 || (len == tail.len() && len < 28) {
            return false;
        }
        tail = &tail[len..];
    }
    true
}

pub fn cases() -> Vec<(&'static str, Vec<u8>)> {
    let field = |declared: u16, actual: usize| {
        let mut bytes = vec![0xa5; actual];
        bytes[..2].copy_from_slice(&0xf900u16.to_be_bytes());
        bytes[2..4].copy_from_slice(&declared.to_be_bytes());
        bytes
    };
    let final_field = field(28, 28);
    vec![
        ("valid final field", final_field.clone()),
        ("valid minimum chain", [field(16, 16), final_field.clone()].concat()),
        ("first length one byte short", [field(15, 16), final_field.clone()].concat()),
        ("first length one byte long", [field(17, 16), final_field.clone()].concat()),
        ("first length skips second header", [field(20, 16), final_field.clone()].concat()),
        ("first length consumes whole chain", [field(44, 16), final_field.clone()].concat()),
        ("final field declares one word too many", [field(16, 16), field(32, 28)].concat()),
        ("final field declares one word too few", [field(16, 16), field(24, 28)].concat()),
        ("largest aligned length exceeds UDP NTP payload", field(65_532, 28)),
        ("zero length", field(0, 28)),
        ("length below header size", field(3, 28)),
        ("unaligned length", field(29, 29)),
        ("declared length exceeds payload", field(256, 28)),
        ("truncated field body", field(28, 27)),
        ("truncated field header", vec![0xf9, 0, 0]),
        (
            "short nonfinal field",
            [field(12, 12), final_field.clone()].concat(),
        ),
        (
            "truncated second field",
            [field(16, 16), field(28, 9)].concat(),
        ),
        ("short final field", [field(16, 16), field(24, 24)].concat()),
        ("MAC-sized tail of 20 bytes", field(20, 20)),
        ("MAC-sized tail of 24 bytes", field(24, 24)),
        ("four zero bytes", vec![0; 4]),
        (
            "stray byte after final field",
            [final_field.clone(), vec![0xa5]].concat(),
        ),
        (
            "MAC-sized suffix after valid field",
            [final_field, vec![0xa5; 20]].concat(),
        ),
    ]
}
