use serde::Serialize;

#[derive(Serialize)]
pub(super) struct PutEntry {
    pub amount: f32,
}
