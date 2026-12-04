"""Dataframe cleaning helpers."""
import pandas as pd

def clean_dataframe(frame: pd.DataFrame) -> pd.DataFrame:
    if frame is None: return pd.DataFrame()
    out=frame.copy().dropna(how="all")
    for col in out.select_dtypes(include="object"):
        out[col]=out[col].map(lambda x: x.strip() if isinstance(x,str) else x)
    return out
