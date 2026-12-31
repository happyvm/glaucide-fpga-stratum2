// SPDX-License-Identifier: Apache-2.0
//! Resolve the entire board profile before reading keys or creating any output.
use std::ffi::OsStr;
use std::path::PathBuf;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Channels {
    Stock,
    Full,
    FullSelection,
    Compact,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Upstream {
    Board,
    France,
    Aconet,
    Chrony,
}

#[derive(Debug, PartialEq, Eq)]
pub(super) enum Profile {
    Server,
    NativeClient,
    Split {
        upstream: Upstream,
        channels: Channels,
        key_file: Option<PathBuf>,
    },
}

pub(super) struct Options {
    pub out: Option<PathBuf>,
    pub profile: Profile,
}

fn select<T>(slot: &mut Option<T>, value: T, error: &'static str) -> Result<(), &'static str> {
    if slot.replace(value).is_some() {
        return Err(error);
    }
    Ok(())
}

pub(super) fn parse(
    args: impl IntoIterator<Item = impl AsRef<OsStr>>,
) -> Result<Options, &'static str> {
    let (mut client, mut native, mut split) = (false, false, false);
    let (mut upstream, mut channels, mut key_file, mut out) = (None, None, None, None);
    const CHANNEL_ERROR: &str = "select only one channel option";
    const UPSTREAM_ERROR: &str = "select only one upstream profile";
    for arg in args {
        let arg = arg.as_ref().to_str().ok_or("expected UTF-8 arguments")?;
        match arg {
            "--with-client" if !client => client = true,
            "--native32" if !native => native = true,
            "--split-clocks" if !split => split = true,
            "--with-client" | "--native32" | "--split-clocks" => {
                return Err("duplicate build option")
            }
            "--transport32" | "--udp32" => {
                return Err("legacy architecture removed, use --with-client --native32")
            }
            "--fr-upstream" => select(&mut upstream, Upstream::France, UPSTREAM_ERROR)?,
            "--aconet-upstream" => select(&mut upstream, Upstream::Aconet, UPSTREAM_ERROR)?,
            "--cmac-upstream" => select(&mut upstream, Upstream::Chrony, UPSTREAM_ERROR)?,
            "--stock-channels" => select(&mut channels, Channels::Stock, CHANNEL_ERROR)?,
            "--full-metadata" => select(&mut channels, Channels::Full, CHANNEL_ERROR)?,
            "--full-selection-queues" => {
                select(&mut channels, Channels::FullSelection, CHANNEL_ERROR)?
            }
            "--cmac-server-keys" | "--cmac-server-keys=" => {
                return Err("use --cmac-server-keys=FILE")
            }
            _ => {
                if let Some(path) = arg.strip_prefix("--cmac-server-keys=") {
                    select(
                        &mut key_file,
                        PathBuf::from(path),
                        "duplicate --cmac-server-keys",
                    )?;
                } else if arg.is_empty() || arg.starts_with('-') {
                    // Do not echo possibly sensitive arguments in diagnostics.
                    return Err("empty argument or unknown option");
                } else {
                    select(
                        &mut out,
                        PathBuf::from(arg),
                        "expected at most one output directory",
                    )?;
                }
            }
        }
    }
    let profile = if split {
        if !(native && client) {
            return Err("--split-clocks requires --with-client --native32");
        }
        Profile::Split {
            upstream: upstream.unwrap_or(Upstream::Board),
            channels: channels.unwrap_or(Channels::Compact),
            key_file,
        }
    } else if upstream.is_some() || channels.is_some() || key_file.is_some() {
        return Err("upstream, channel and server key options require --split-clocks");
    } else if client {
        Profile::NativeClient
    } else if native {
        return Err("--native32 requires --with-client");
    } else {
        Profile::Server
    };
    Ok(Options { out, profile })
}

#[cfg(test)]
mod tests {
    use super::*;
    const SPLIT: [&str; 3] = ["--with-client", "--native32", "--split-clocks"];
    const UPSTREAMS: [&str; 3] = ["--fr-upstream", "--aconet-upstream", "--cmac-upstream"];
    const CHANNELS: [&str; 3] = [
        "--stock-channels",
        "--full-metadata",
        "--full-selection-queues",
    ];

    #[test]
    fn resolves_profiles_independently_of_option_order() {
        assert_eq!(parse(["build"]).unwrap().profile, Profile::Server);
        assert_eq!(
            parse(["--with-client"]).unwrap().profile,
            Profile::NativeClient
        );
        assert_eq!(
            parse(SPLIT).unwrap().profile,
            Profile::Split {
                upstream: Upstream::Board,
                channels: Channels::Compact,
                key_file: None,
            }
        );
        for (u, upstream) in
            UPSTREAMS
                .into_iter()
                .zip([Upstream::France, Upstream::Aconet, Upstream::Chrony])
        {
            for (c, channels) in
                CHANNELS
                    .into_iter()
                    .zip([Channels::Stock, Channels::Full, Channels::FullSelection])
            {
                let args = ["build", c, "--cmac-server-keys=path with =.keys", u];
                for options in [
                    parse(args.into_iter().chain(SPLIT)),
                    parse(SPLIT.into_iter().chain(args).rev()),
                ] {
                    let opts = options.unwrap();
                    assert_eq!(opts.out, Some("build".into()));
                    assert_eq!(
                        opts.profile,
                        Profile::Split {
                            upstream,
                            channels,
                            key_file: Some("path with =.keys".into()),
                        }
                    );
                }
            }
        }
    }

    #[test]
    fn rejects_conflicts_and_duplicates_in_both_orders() {
        for group in [UPSTREAMS, CHANNELS] {
            for a in group {
                for b in group {
                    assert!(parse(SPLIT.into_iter().chain([a, b])).is_err());
                }
            }
        }
        for flag in SPLIT {
            assert!(parse(SPLIT.into_iter().chain([flag])).is_err());
        }
        for (a, b) in [("first", "second"), ("second", "first"), ("same", "same")] {
            let keys = [
                format!("--cmac-server-keys={a}"),
                format!("--cmac-server-keys={b}"),
            ];
            assert!(parse(SPLIT.into_iter().chain(keys.iter().map(String::as_str))).is_err());
        }
    }

    #[test]
    fn rejects_ignored_or_incomplete_arguments() {
        for flag in UPSTREAMS
            .into_iter()
            .chain(CHANNELS)
            .chain(["--cmac-server-keys=file"])
        {
            assert!(parse(["--with-client", "--native32", flag]).is_err());
        }
        for args in [
            ["--split-clocks", "--with-client"],
            ["--native32", "--split-clocks"],
            ["--native32", "out"],
        ] {
            assert!(parse(args).is_err());
        }
        for args in [
            ["out", "extra"],
            ["out", "--typo"],
            ["out", "-f"],
            ["out", ""],
            ["--cmac-server-keys", "file"],
            ["out", "--cmac-server-keys="],
        ] {
            assert!(parse(SPLIT.into_iter().chain(args)).is_err());
        }
    }
}
