// SPDX-License-Identifier: Apache-2.0
//! Writes the Verilog of the board build (task T1.11) to `out/top/`:
//! `arty_top.v` (the generated module tree of `ArtyBoard`, one module per
//! unit plus the registered channel module `arty_top_txhdl_chan`), a copy
//! of the board wrapper `arty_top_board.v`, the shared `arty_reset.v`, and
//! `files.f`, the list of sources in compile order for Vivado
//! (`tools/vivado/build.tcl`). Run from anywhere in the workspace:
//! `cargo run -p ntp_fpga --bin top_gen` (an optional argument overrides
//! the output directory).
//!
//! The module tree goes through [`ntp_fpga::top::fix_rst_clash`] (a
//! local `rst` wire of two units; see its documentation).
//!
//! `--with-client` writes the stratum-2 build instead (`ArtyBoardWithClient`:
//! the server and the NTP client wired, task T1.14,
//! `docs/top-client-hooks.md`), with the same file names (one module tree
//! `arty_top.v` plus the same wrapper).
//! `--fr-upstream` selects four fixed French IPv4 sources on the prototype LAN.
//! `--aconet-upstream` selects the fixed ACOnet IPv4 source for the split-clock build.
//! `--cmac-server-keys=<file>` enables mixed plain and AES128-authenticated serving.
//! Split-clock builds use the local two-entry Arty channel. Pass
//! `--stock-channels` to emit the original TxHDL implementation for comparison.
//! `--full-metadata` keeps the Arty channel but disables packet compression.
//! `--full-selection-queues` retains two slots on the three Selected links.
use ntp_fpga::config::{Board, BoardAconet, BoardChrony, BoardFrance, ConfigSet, ServerCmac};
use ntp_fpga::ntp_server32::CMAC_CLIENTS;
use ntp_fpga::top::{
    fix_rst_clash, ArtyBoard, ArtyBoardNative32, ArtyBoardSplit32Of,
    ArtyBoardWithClient, ArtyBoardWithClient32, ArtyBoardWithClientUdp32,
};
use std::path::PathBuf;

#[path = "top_gen/board_reset.rs"]
mod board_reset;
#[path = "top_gen/channel.rs"]
mod channel;
#[path = "top_gen/metadata.rs"]
mod metadata;

fn client_keys(contents: &str) -> Result<[u128; CMAC_CLIENTS], String> {
    let mut keys = [0; CMAC_CLIENTS];
    for (index, line) in contents.lines().enumerate() {
        let line = line.split('#').next().unwrap_or("").trim();
        if line.is_empty() {
            continue;
        }
        let mut fields = line.split_whitespace();
        let invalid = || format!("invalid AES128 client key on line {}", index + 1);
        let id = fields.next().and_then(|id| id.parse::<usize>().ok())
            .filter(|id| (1..=CMAC_CLIENTS).contains(id)).ok_or_else(invalid)?;
        if fields.next() != Some("AES128") {
            return Err(invalid());
        }
        let hex = fields.next().and_then(|key| key.strip_prefix("HEX:"))
            .filter(|hex| hex.len() == 32 && hex.bytes().all(|b| b.is_ascii_hexdigit()))
            .ok_or_else(invalid)?;
        let key = u128::from_str_radix(hex, 16).map_err(|_| invalid())?;
        if key == 0 || keys[id - 1] != 0 || keys.contains(&key) || fields.next().is_some() {
            return Err(invalid());
        }
        keys[id - 1] = key;
    }
    if keys.iter().all(|&key| key == 0) {
        return Err("the client key file is empty".into());
    }
    Ok(keys)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn provisions_all_key_ids_in_chrony_format() {
        let contents: String = (1..=CMAC_CLIENTS)
            .rev()
            .map(|id| format!("{id} AES128 HEX:{id:032x}\n"))
            .collect();
        let keys = client_keys(&contents).unwrap();
        assert!(keys.into_iter().eq((1..=CMAC_CLIENTS).map(|id| id as u128)));
    }

    #[test]
    fn provisioned_k1_matches_nist_and_disabled_slots_remain_zero() {
        let keys = client_keys("1024 AES128 HEX:2b7e151628aed2a6abf7158809cf4f3c").unwrap();
        let k1 = ntp_fpga::ntp_cmac::server_subkeys(&keys);
        assert!(k1[..1023].iter().all(|&x| x == 0));
        assert_eq!(k1[1023], 0xfbeed618357133667c85e08f7236a8de);
    }

    #[test]
    fn refuses_ambiguous_or_empty_key_files() {
        let key = "1234567890abcdef1234567890abcdef";
        for contents in [
            "# no keys".into(),
            format!("0 AES128 HEX:{key}"),
            format!("1025 AES128 HEX:{key}"),
            format!("1 AES128 HEX:{key}\n1 AES128 HEX:{:032x}", 2),
            format!("1 AES128 HEX:{key}\n2 AES128 HEX:{key}"),
            format!("1 SHA256 HEX:{key}"),
            format!("1 AES128 HEX:{:032x}", 0),
        ] {
            assert!(client_keys(&contents).is_err());
        }
    }
}

fn authenticated_top<C: ConfigSet>(keys: &[u128; CMAC_CLIENTS]) -> String {
    let mut top = ArtyBoardSplit32Of::<ServerCmac<C>>::lowered("arty_top");
    let core = top.instances.iter_mut().find(|inst| inst.name == "core")
        .expect("split-clock core");
    let server = core.unit.instances.iter_mut().find(|inst| inst.name == "server")
        .expect("native NTP server");
    server.unit.init("cmac_keys", keys);
    let subkeys = ntp_fpga::ntp_cmac::server_subkeys(keys);
    server.unit.init("cmac_subkeys", &subkeys);
    // Vivado uses rom_style for block ROMs without a write port.
    let mut verilog = top.verilog();
    for name in ["cmac_keys", "cmac_subkeys"] {
        let declaration = format!("  reg [127:0] {name} [0:1023];");
        assert_eq!(verilog.matches(&declaration).count(), 1, "{name} ROM declaration");
        verilog = verilog.replace(&declaration,
            &format!("  (* rom_style = \"block\" *) reg [127:0] {name} [0:1023];"));
    }
    verilog
}

fn split_top<C: ConfigSet>(keys: Option<&[u128; CMAC_CLIENTS]>) -> String {
    let v = match keys {
        Some(table) => authenticated_top::<C>(table),
        None => ArtyBoardSplit32Of::<C>::verilog("arty_top"),
    };
    fix_rst_clash(&v)
}

#[derive(Clone, Copy)]
enum Channels {
    Stock,
    Full,
    FullSelection,
    Compact,
}

fn split_board<C: ConfigSet>(keys: Option<&[u128; CMAC_CLIENTS]>, mode: Channels) -> String {
    let mut rtl = board_reset::split_clock_resets(&split_top::<C>(keys));
    if !matches!(mode, Channels::Stock) {
        channel::use_arty_channel(&mut rtl);
    }
    if matches!(mode, Channels::Compact | Channels::FullSelection) {
        metadata::compact::<C>(&mut rtl);
    }
    if matches!(mode, Channels::Compact) {
        channel::use_selected_stages(&mut rtl);
    }
    rtl
}

fn main() {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..");
    let args: Vec<String> = std::env::args().skip(1).collect();
    let with_client = args.iter().any(|a| a == "--with-client");
    let transport32 = args.iter().any(|a| a == "--transport32");
    let udp32 = args.iter().any(|a| a == "--udp32");
    let split = args.iter().any(|a| a == "--split-clocks");
    let channels = if args.iter().any(|a| a == "--stock-channels") {
        Channels::Stock
    } else if args.iter().any(|a| a == "--full-metadata") {
        Channels::Full
    } else if args.iter().any(|a| a == "--full-selection-queues") {
        Channels::FullSelection
    } else {
        Channels::Compact
    };
    let native32 = args.iter().any(|a| a == "--native32");
    let france = args.iter().any(|a| a == "--fr-upstream");
    let aconet = args.iter().any(|a| a == "--aconet-upstream");
    let cmac = args.iter().any(|a| a == "--cmac-upstream");
    let key_file = args.iter().find_map(|arg| arg.strip_prefix("--cmac-server-keys="));
    assert!(key_file.is_none() || split, "--cmac-server-keys requires --split-clocks");
    let upstream_count = [france, aconet, cmac].into_iter().filter(|&on| on).count();
    assert!(upstream_count <= 1, "select only one split-clock upstream profile");
    assert!(upstream_count == 0 || split, "upstream profiles require --split-clocks");
    if cmac {
        let enabled = BoardChrony::UPSTREAM.iter().zip(BoardChrony::UPSTREAM_CMAC);
        let mut signed = false;
        for ((_, _, active), (id, key)) in enabled {
            if *active {
                assert_eq!(id == 0, key == 0, "each enabled upstream requires both CMAC ID and key, or neither");
                signed |= id != 0;
            }
        }
        assert!(signed, "configure at least one signed upstream for the CMAC build");
    }
    assert!(
        !split || (native32 && with_client),
        "--split-clocks requires --with-client --native32"
    );
    assert!(
        !native32 || with_client,
        "--native32 requires --with-client"
    );
    assert!(
        !udp32 || (with_client && transport32),
        "--udp32 requires --with-client --transport32"
    );
    assert!(
        !transport32 || with_client,
        "--transport32 requires --with-client"
    );
    let out = args
        .iter()
        .find(|a| !a.starts_with("--"))
        .map(PathBuf::from)
        .unwrap_or_else(|| root.join("out").join("top"));
    std::fs::create_dir_all(&out).expect("create the output directory");
    let v = if split {
        let keys = key_file.map(|file| {
            let contents = std::fs::read_to_string(file).expect("read the client key file");
            client_keys(&contents).unwrap_or_else(|err| panic!("{err}"))
        });
        if france {
            split_board::<BoardFrance>(keys.as_ref(), channels)
        } else if cmac {
            split_board::<BoardChrony>(keys.as_ref(), channels)
        } else if aconet {
            split_board::<BoardAconet>(keys.as_ref(), channels)
        } else {
            split_board::<Board>(keys.as_ref(), channels)
        }
    } else if native32 {
        fix_rst_clash(&ArtyBoardNative32::verilog("arty_top"))
    } else if udp32 {
        fix_rst_clash(&ArtyBoardWithClientUdp32::verilog("arty_top"))
    } else if transport32 {
        fix_rst_clash(&ArtyBoardWithClient32::verilog("arty_top"))
    } else if with_client {
        fix_rst_clash(&ArtyBoardWithClient::verilog("arty_top"))
    } else {
        fix_rst_clash(&ArtyBoard::verilog("arty_top"))
    };
    let v = if split { v } else { board_reset::split_clock_resets(&v) };
    std::fs::write(out.join("arty_top.v"), &v).expect("write arty_top.v");
    let wrapper_name = if split {
        "rtl/hdl/arty_top_board_split32.v"
    } else {
        "rtl/hdl/arty_top_board.v"
    };
    let wrapper =
        std::fs::read_to_string(root.join(wrapper_name)).expect("read rtl/hdl/arty_top_board.v");
    std::fs::write(out.join("arty_top_board.v"), wrapper).expect("write arty_top_board.v");
    std::fs::copy(root.join("rtl/hdl/arty_reset.v"), out.join("arty_reset.v"))
        .expect("copy arty_reset.v");
    let files = "arty_top.v\narty_reset.v\narty_top_board.v\n";
    std::fs::write(out.join("files.f"), files).expect("write files.f");
    let modules = v.lines().filter(|l| l.starts_with("module ")).count();
    println!(
        "{}: arty_top.v ({} modules, {} lines), arty_reset.v, arty_top_board.v, files.f",
        out.display(),
        modules,
        v.lines().count()
    );
}
