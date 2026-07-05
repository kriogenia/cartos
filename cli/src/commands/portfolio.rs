use chrono::{Local, NaiveDate, ParseError};
use clap::{Args, Subcommand};
use console::style;
use inquire::Confirm;

use crate::{
    client::{Client, requests::PatchDay},
    commands::MyCommand,
    errors::RequestError,
};

#[derive(Debug, Args)]
pub struct Command {
    /// Name of the portfolio
    name: String,
    /// Subcommand to run
    #[command(subcommand)]
    action: Action,
    /// Date of the action to run, uses YYYY-mm-dd format. Defaults to today.
    #[arg(long, default_value=None)]
    date: Option<String>,
}

#[derive(Debug, Subcommand)]
pub enum Action {
    /// Get portfolio information
    Get,
    /// Deletes the specified portfolio
    Delete,
    /// Set portfolio amount
    Set {
        /// New value for the portfolio
        #[arg(default_value=None)]
        amount: Option<f32>,
        /// Adds a contribution for the portfolio
        #[arg(long, default_value=None)]
        contribution: Option<f32>,
        /// Signals a charge for the portfolio
        #[arg(long, default_value=None)]
        charge: Option<f32>,
    },
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        let client = Client::default();

        match self.action {
            Action::Get => self.get(&client).await,
            Action::Delete => self.delete(&client).await,
            Action::Set {
                amount,
                contribution,
                charge,
            } => {
                self.set(
                    &client,
                    PatchDay {
                        amount,
                        contribution,
                        charge,
                    },
                )
                .await
            }
        }
    }
}

impl Command {
    async fn get(&self, client: &Client) -> miette::Result<()> {
        let portfolio = client.get_portfolio(&self.name).await?;

        let symbol = portfolio.currency.symbol();

        let profit: f32 = portfolio.profit.parse().expect("valid number");
        let profit_percent = portfolio.profit_percent.unwrap_or("-".to_string());
        let profit = match profit {
            0.0 => style(profit_percent),
            0.0.. => style(format!("+{profit_percent}{symbol}")).green(),
            ..0.0 => style(format!("{profit_percent}{symbol}")).red(),
            _ => unreachable!("all ranges covered"),
        };

        println!();
        println!(
            "{} Portfolio {} {}",
            style(">").bold().cyan(),
            style(portfolio.name).bold().cyan(),
            style(format!("({})", portfolio.creation_date)).dim()
        );
        println!("  {:20}{:>8}{symbol}", "Current value:", portfolio.amount);
        println!("  {:20}{:>8}{symbol}", "Investment:", portfolio.investment);
        println!(
            "  {:20}{:>8}{symbol} ({profit})",
            "Profit:", portfolio.profit
        );
        println!();

        Ok(())
    }

    async fn delete(&self, client: &Client) -> miette::Result<()> {
        match Confirm::new(&format!("Do you want to want delete {}?", self.name))
            .with_default(false)
            .prompt()
        {
            Ok(true) => client.delete_portfolio(&self.name).await?,
            _ => println!("Aborting..."),
        }

        Ok(())
    }

    async fn set(&self, client: &Client, request: PatchDay) -> miette::Result<()> {
        let date = &self.date()?;
        let day = client
            .patch_portofolio_date(&self.name, date, request)
            .await?;

        println!("{date}:");
        println!("\tContribution: {}", day.contribution);
        println!("\tCharge: {}", day.charge);
        println!("\tAmount: {}", day.amount);

        Ok(())
    }

    fn date(&self) -> miette::Result<String> {
        // TODO: accept yesterday and today
        let date = self
            .date
            .clone()
            .unwrap_or_else(|| format!("{}", Local::now().format("%Y-%m-%d")));

        if NaiveDate::parse_from_str(&date, "%Y-%m-%d").is_err() {
            return Err(RequestError::<ParseError>::InvalidDate {
                date: date.to_string(),
            })?;
        }

        Ok(date)
    }
}
