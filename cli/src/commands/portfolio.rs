use clap::Args;
use console::style;

use crate::{client::Client, commands::MyCommand};

#[derive(Debug, Args)]
pub struct Command {
    /// Name of the portfolio
    #[arg()]
    name: String,
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        let client = Client::default();
        let portfolio = client.get_portfolio(&self.name).await?;

        let symbol = match portfolio.currency.as_ref() {
            "EUR" => "€",
            _ => "",
        };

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
        println!(
            "  {:20}{:>8}{symbol}",
            "Monthly variance:", portfolio.average_variance
        );
        println!();

        Ok(())
    }
}
