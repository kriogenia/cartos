#![warn(clippy::pedantic)]

use clap::Parser;

use crate::commands::Cli;

mod commands;
mod errors;

fn main() -> miette::Result<()> {
    Cli::parse().run()
}
