import pandas as pd
import sqlite3
import logging
from sqlalchemy import create_engine
from ingestion_db import ingest_db   ##Jo Already banaya hai 

engine = create_engine("sqlite:///inventory.db")

logging.basicConfig(
    filename='logs/vendor_performance.log',
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filemode="a"
)

def create_vendor_summary(conn):
    query = """
    WITH FreightSummary as (
        Select VendorNumber, Sum(Freight) As FreightCost
        from vendor_invoice
        group by VendorNumber
    ),
    PurchaseSummary as (
        Select p.VendorNumber,
               p.VendorName,
               p.Brand,
               p.Description,
               p.PurchasePrice,
               pp.Price as ActualPrice,
               pp.Volume,
               Sum(p.Quantity) as TotalPurchaseQuantity,
               Sum(p.Dollars) as TotalPurchaseDollars
        from Purchases p
        join Purchase_prices pp on p.Brand = pp.Brand
        where p.PurchasePrice > 0
        Group by p.VendorNumber, p.VendorName, p.Brand, p.Description, 
                 p.PurchasePrice, pp.Price, pp.Volume
    ),
    SalesSummary as (
        Select VendorNo,
               Brand,
               Sum(SalesQuantity) as TotalSalesQuantity,
               Sum(SalesDollars) as TotalSalesDollars,
               Sum(SalesPrice) as TotalSalesPrice,
               Sum(ExciseTax) as TotalExciseTax
        from sales
        group by VendorNo, Brand
    )
    Select ps.VendorNumber,
           ps.VendorName,
           ps.Brand,
           ps.Description,
           ps.PurchasePrice,
           ps.ActualPrice,
           ps.Volume,
           ps.TotalPurchaseQuantity,
           ps.TotalPurchaseDollars,
           ss.TotalSalesQuantity,
           ss.TotalSalesDollars,
           ss.TotalSalesPrice,
           ss.TotalExciseTax,
           fs.FreightCost
    From PurchaseSummary ps
    left join SalesSummary ss
        on ps.VendorNumber = ss.VendorNo
       and ps.Brand = ss.Brand
    left join FreightSummary fs
        on ps.VendorNumber = fs.VendorNumber
    order by ps.TotalPurchaseDollars desc
    """
    return pd.read_sql_query(query, conn)

def clean_data(df):
    # datatype conversion
    df['Volume'] = df['Volume'].astype(float)
    df.fillna(0, inplace=True)

    # string cleaning
    df['VendorName'] = df['VendorName'].str.strip()
    df['Description'] = df['Description'].str.strip()

    # new calculated columns
    df['GrossProfit'] = df['TotalSalesDollars'] - df['TotalPurchaseDollars']
    df['ProfitMargin'] = (df['GrossProfit'] / df['TotalSalesDollars'].replace(0, 1)) * 100
    df['StockTurnover'] = df['TotalSalesQuantity'] / df['TotalPurchaseQuantity'].replace(0, 1)
    df['SalesToPurchaseRatio'] = df['TotalSalesDollars'] / df['TotalPurchaseDollars'].replace(0, 1)

    return df


if __name__ == "__main__":
    conn = sqlite3.connect("inventory.db")

    logging.info("Creating Vendor Summary...")
    summary_df = create_vendor_summary(conn)

    logging.info("Cleaning and enriching data...")
    final_df = clean_data(summary_df)

    logging.info("Ingesting data into DB...")
    ingest_db(final_df, "vendor_sales_summary", engine)

    logging.info("Vendor Performance Analysis Completed!")
    print(final_df.head())