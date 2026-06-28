use clap::{Args, Subcommand};
use console::style;
use time::{Date, error::InvalidFormatDescription, format_description};

use crate::{client::Client, commands::MyCommand, errors::RequestError};

#[derive(Debug, Args)]
pub struct Command {
    /// Name of the portfolio
    name: String,
    /// Subcommand to run
    #[command(subcommand)]
    action: Action,
}

#[derive(Debug, Subcommand)]
pub enum Action {
    /// Get portfolio information
    Get,
    /// Set portfolio amount
    Set {
        /// New value for the portfolio
        amount: f32,
        /// Date of the amount to set
        date: String,
    },
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        let client = Client::default();
        match self.action {
            Action::Get => self.get(&client).await,
            Action::Set { amount, ref date } => {
                self.set(&client, amount, date).await?;
                self.get(&client).await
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
            ..0.0 => style(format!("-{profit_percent}{symbol}")).red(),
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

    async fn set(&self, client: &Client, amount: f32, date: &str) -> miette::Result<()> {
        let format = format_description::parse_borrowed::<3>("[year]-[month]-[day]").unwrap();
        if Date::parse(date, &format).is_err() {
            return Err(RequestError::<InvalidFormatDescription>::InvalidDate {
                date: date.to_string(),
            })?;
        }

        client
            .put_portfolio_amount(&self.name, amount, date)
            .await?;
        Ok(())
    }
}
