use serde::Serialize;

#[derive(Serialize)]
pub struct PatchDay {
    pub amount: Option<f32>,
    pub contribution: Option<f32>,
    pub charge: Option<f32>,
}
