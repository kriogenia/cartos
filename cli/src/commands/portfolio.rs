use clap::Args;

use crate::commands::MyCommand;

#[derive(Debug, Args)]
pub struct Command {
    /// Name of the portfolio
    #[arg()]
    name: String,
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        println!("Hello world");
        Ok(())
    }
}
