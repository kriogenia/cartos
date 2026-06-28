use reqwest::Client as RClient;
use url::Url;

use crate::{
    errors::RequestError,
    models::{Portfolio, Report},
};

const PATH: &str = "http://127.0.0.1:8000";

type Error = RequestError<reqwest::Error>;
type Result<T> = std::result::Result<T, Error>;

pub struct Client {
    base_path: String,
}

impl Default for Client {
    fn default() -> Self {
        Self {
            base_path: PATH.to_string(),
        }
    }
}

impl Client {
    pub async fn get_portfolio(self, name: &str) -> Result<Portfolio> {
        let url = format!("{}/v1/portfolio/{}", self.base_path, name);
        let url = Url::parse(&url).map_err(|source| RequestError::InvalidUrl { url, source })?;
        Ok(reqwest::get(url).await?.json::<Portfolio>().await?)
    }

    pub async fn get_report(self, portfolio: &str, period: Option<String>) -> Result<Report> {
        let url = format!("{}/v1/portfolio/{}/report", self.base_path, portfolio);
        let url = Url::parse(&url).map_err(|source| RequestError::InvalidUrl { url, source })?;

        let mut request = RClient::builder().build()?.get(url);
        if let Some(period) = period {
            request = request.query(&[("period", &period)]);
        }

        Ok(request.send().await?.json::<Report>().await?)
    }
}
