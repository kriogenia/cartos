use clap::{Args, ValueEnum};
use console::{Color, style};

use crate::{client::Client, commands::MyCommand};

#[derive(Args, Debug)]
pub struct Command {
    /// Name of the portfolio
    portfolio: String,
    /// Period to group by
    #[arg(long)]
    period: Option<Period>,
}

#[derive(Clone, Debug, strum::Display, ValueEnum)]
pub enum Period {
    #[strum(serialize = "day")]
    Day,
    #[strum(serialize = "month")]
    Month,
    #[strum(serialize = "year")]
    Year,
}

impl MyCommand for Command {
    async fn run(self) -> miette::Result<()> {
        let client = Client::default();
        let period = self.period.map(|p| p.to_string());
        let report = client.get_report(&self.portfolio, period).await?;

        let symbol = report.currency.symbol();

        println!();

        let headline = format!(
            "{:>12}{:>12}{:>12}{:>12}{:>12}{:>12}{:>12}{:>12}{:>12}{:>12}{:>12}  ",
            "Date",
            "Input",
            "Charge",
            "Value",
            "Investment",
            "Profit",
            "Profit%",
            "Variance",
            "Variance%",
            "YTD",
            "YTD%",
        );
        println!("{}", style(headline).bold().black().bg(Color::Cyan));

        for (i, row) in report.data.iter().enumerate() {
            let mut line = style(format!(
                "{:>12}{:>11}{symbol}{:>11}{symbol}{:>11}{symbol}{:>11}{symbol}{:>11}{symbol}{:>11}%{:>11}{symbol}{:>11}%{:>11}{symbol}{:>11}%  ",
                row.date(),
                row.contribution,
                row.charge,
                row.value,
                row.investment,
                row.profit.amount,
                row.profit.pct,
                row.profit.variance,
                row.profit.variance_pct,
                row.profit.ytd,
                row.profit.ytd_pct,
            ));
            if i % 2 != 0 {
                line = line.bg(Color::TrueColor(36, 39, 58)); // Macchiato Base
            }

            println!("{line}");
        }

        let mean = format!(
            "{:>12}{:>11}{symbol}{:>11}{symbol}{:>11}{symbol}{:>11}{symbol}{:>11}{symbol}{:>11}%{:>11}{symbol}{:>11}%{:>11}{symbol}{:>11}%  ",
            "Mean",
            report.aggregations.mean.contribution,
            report.aggregations.mean.charge,
            report.aggregations.mean.value,
            report.aggregations.mean.investment,
            report.aggregations.mean.profit.amount,
            report.aggregations.mean.profit.pct,
            report.aggregations.mean.profit.variance,
            report.aggregations.mean.profit.variance_pct,
            report.aggregations.mean.profit.ytd,
            report.aggregations.mean.profit.ytd_pct,
        );
        println!("{}", style(mean).bold().cyan().bg(Color::Black));

        println!();

        Ok(())
    }
}
