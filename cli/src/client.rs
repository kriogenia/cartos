use reqwest::Client as RClient;
use url::Url;

use crate::{
    client::requests::PatchDay,
    errors::RequestError,
    models::{Day, Portfolio, Report},
};

pub mod requests;

const PATH: &str = "http://127.0.0.1:8000";

type Error = RequestError<reqwest::Error>;
type Result<T> = std::result::Result<T, Error>;

macro_rules! format_url {
    ($($arg:tt)*) => {{
        let url = format!($($arg)*);
        Url::parse(&url).map_err(|source| RequestError::InvalidUrl { url, source })?
    }}
}

pub struct Client {
    base_path: String,
    client: RClient,
}

impl Default for Client {
    fn default() -> Self {
        Self {
            base_path: PATH.to_string(),
            client: RClient::builder().build().unwrap(),
        }
    }
}

impl Client {
    pub async fn get_portfolio(&self, portfolio: &str) -> Result<Portfolio> {
        let url = format_url!("{}/v1/portfolio/{portfolio}", self.base_path);
        Ok(self
            .client
            .get(url)
            .send()
            .await?
            .error_for_status()?
            .json::<Portfolio>()
            .await?)
    }

    pub async fn delete_portfolio(&self, portfolio: &str) -> Result<()> {
        let url = format_url!("{}/v1/portfolio/{portfolio}", self.base_path);
        self.client.delete(url).send().await?.error_for_status()?;
        Ok(())
    }

    pub async fn patch_portofolio_date(
        &self,
        portfolio: &str,
        date: &str,
        request: PatchDay,
    ) -> Result<Day> {
        let url = format_url!("{}/v1/portfolio/{portfolio}/{date}", self.base_path);

        Ok(self
            .client
            .patch(url)
            .json(&request)
            .send()
            .await?
            .error_for_status()?
            .json::<Day>()
            .await?)
    }

    pub async fn get_report(&self, portfolio: &str, period: Option<&String>) -> Result<Report> {
        let url = format_url!("{}/v1/portfolio/{portfolio}/report", self.base_path);

        let mut request = self.client.get(url);
        if let Some(period) = period {
            request = request.query(&[("period", &period)]);
        }

        Ok(request.send().await?.json::<Report>().await?)
    }
}
