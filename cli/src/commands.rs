use clap::{Parser, Subcommand};

mod portfolio;
mod report;

#[allow(clippy::struct_excessive_bools)] // this are command flags, not states
#[derive(Debug, Parser)]
#[command(
    name = "cartos",
    about,
    infer_long_args = true,
    infer_subcommands = true,
    term_width = 100,
    version
)]
pub struct Cli {
    #[command(subcommand)]
    command: Command,
}

impl Cli {
    pub fn run(self) -> miette::Result<()> {
        miette::set_hook(Box::new(|_| {
            Box::new(miette::MietteHandlerOpts::new().tab_width(4).build())
        }))
        .unwrap();

        tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .unwrap()
            .block_on(async { self.command.run().await })
    }
}

#[derive(Debug, Subcommand)]
enum Command {
    Portfolio(portfolio::Command),
    Report(report::Command),
}

trait MyCommand {
    async fn run(self) -> miette::Result<()>;
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        match self {
            Command::Portfolio(c) => c.run().await,
            Command::Report(c) => c.run().await,
        }
    }
}
