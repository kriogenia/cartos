#![warn(clippy::pedantic)]

use clap::Parser;

use crate::commands::Cli;

mod client;
mod commands;
mod errors;
mod models;

fn main() -> miette::Result<()> {
    Cli::parse().run()
}
