use clap::Args;

use crate::{client::Client, commands::MyCommand};

#[derive(Debug, Args)]
pub struct Command {
    /// Name of the portfolio
    #[arg()]
    portfolio: String,
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        let client = Client::default();
        let report = client.get_report(&self.portfolio).await?;
        print!("{report:?}");

        Ok(())
    }
}
