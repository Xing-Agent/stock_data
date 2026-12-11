const TAGS = {
  'us-gaap': [
    // 原 35 个字段用到的标签
    'Revenues', 'RevenueFromContractWithCustomerExcludingAssessedTax', 'SalesRevenueNet', 'CostOfGoodsAndServicesSold', 'CostOfRevenue',
    'NetIncomeLoss', 'ProfitLoss', 'EarningsPerShareDiluted', 'AssetsCurrent', 'LiabilitiesCurrent', 'LongTermDebtNoncurrent', 'Assets',
    'StockholdersEquity', 'NetCashProvidedByUsedInOperatingActivities', 'WeightedAverageNumberOfDilutedSharesOutstanding',
    'IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest', 'InterestExpense', 'InterestExpenseNonoperating',
    'IntangibleAssetsNetExcludingGoodwill', 'Goodwill', 'CashAndCashEquivalentsAtCarryingValue', 'AccountsReceivableNetCurrent', 'InventoryNet',
    'Liabilities', 'ShortTermBorrowings', 'DebtCurrent', 'LongTermDebtCurrent', 'RetainedEarningsAccumulatedDeficit', 'ResearchAndDevelopmentExpense',
    'ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost', 'PaymentsToAcquirePropertyPlantAndEquipment', 'PaymentsToAcquireProductiveAssets',
    'PaymentsOfDividends', 'PaymentsOfDividendsCommonStock', 'PaymentsForRepurchaseOfCommonStock', 'ProceedsFromIssuanceOfCommonStock',
    'DepreciationDepletionAndAmortization', 'DepreciationAmortizationAndAccretionNet',
    // 第 2 条新加
    'PropertyPlantAndEquipmentNet', 'GrossProfit', 'OperatingIncomeLoss',
    'PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization',
    'PropertyPlantAndEquipmentGross', 'PropertyPlantAndEquipmentNetIncludingFinanceLease',
    // 第 5 条 F-Score 缺口候补(以后分析用哪个补)
    'LongTermDebt', 'LongTermDebtAndCapitalLeaseObligations', 'LongTermDebtAndCapitalLeaseObligationsCurrent', 'LongTermDebtNoncurrentExcludingCurrentPortion',
    'OtherLongTermDebtNoncurrent', 'SeniorLongTermNotes', 'ConvertibleNotesPayable', 'LongTermNotesPayable', 'OperatingLeaseLiabilityNoncurrent',
    'SalesRevenueGoodsNet', 'SalesRevenueServicesNet', 'RevenuesNetOfInterestExpense', 'InterestAndDividendIncomeOperating', 'RevenueFromContractWithCustomerIncludingAssessedTax',
    'CostOfGoodsSold', 'CostOfServices', 'CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization',
    'CommonStockSharesOutstanding', 'WeightedAverageNumberOfSharesOutstandingBasic', 'EarningsPerShareBasic', 'NetIncomeLossAvailableToCommonStockholdersBasic',
    'IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments',
    'IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic', 'IncomeLossFromContinuingOperations', 'IncomeTaxExpenseBenefit',
    'InterestExpenseDebt', 'InterestPaidNet', 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest', 'LiabilitiesAndStockholdersEquity',
    'CommonStockDividendsPerShareDeclared', 'CommonStockDividendsPerShareCashPaid', 'SellingGeneralAndAdministrativeExpense', 'OperatingExpenses',
    'CostsAndExpenses', 'Depreciation', 'DepreciationAndAmortization', 'AmortizationOfIntangibleAssets', 'CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents',
    'Cash', 'NetCashProvidedByUsedInOperatingActivitiesContinuingOperations',
  ],
  'ifrs-full': ['Revenue', 'ProfitLoss', 'ProfitLossAttributableToOwnersOfParent', 'Assets', 'CurrentAssets', 'CurrentLiabilities', 'Liabilities', 'Equity',
    'EquityAttributableToOwnersOfParent', 'PropertyPlantAndEquipment', 'CashFlowsFromUsedInOperatingActivities', 'GrossProfit', 'ProfitLossFromOperatingActivities',
    'DilutedEarningsLossPerShare', 'BasicEarningsLossPerShare', 'CostOfSales', 'ProfitLossBeforeTax', 'FinanceCosts', 'Goodwill',
    'IntangibleAssetsOtherThanGoodwill', 'CashAndCashEquivalents', 'NoncurrentPortionOfNoncurrentBorrowings', 'NoncurrentBorrowings',
    'PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities', 'DividendsPaidClassifiedAsFinancingActivities', 'RetainedEarnings',
    'WeightedAverageShares', 'AdjustedWeightedAverageShares', 'NumberOfSharesOutstanding'],
  'dei': ['EntityCommonStockSharesOutstanding', 'EntityPublicFloat'],
};

window.TAGS=TAGS; window.R={}; window.ERR=[]; window.DONE=false; window.NDONE=0;
const want=new Set(); for(const [tx,ts] of Object.entries(TAGS)) for(const t of ts) want.add(tx+':'+t);
const sleep=ms=>new Promise(z=>setTimeout(z,ms));
async function get(url){ for(let k=0;k<6;k++){ const r=await fetch(url); if(r.status===429||r.status===403){await sleep(4000*(k+1));continue;} return r;} return {status:999,ok:false}; }
function rows(fl){ const o=[]; const n=fl.accessionNumber.length; for(let i=0;i<n;i++) o.push([fl.accessionNumber[i],fl.form[i],fl.filingDate[i],fl.acceptanceDateTime[i],fl.items[i]||'',fl.reportDate[i]||'',fl.primaryDocument[i]||'']); return o; }
async function one(c){
  const p=c.padStart(10,'0');
  const r=await get('https://data.sec.gov/api/xbrl/companyfacts/CIK'+p+'.json');
  if(r.status===404){ window.R[c]={none:1}; return; }
  if(!r.ok){ window.ERR.push([c,'cf',r.status]); return; }
  const j=await r.json(); const u={};
  for(const [tx,tags] of Object.entries(j.facts||{})) for(const [t,o] of Object.entries(tags)){
    if(!want.has(tx+':'+t)) continue;
    for(const [unit,arr] of Object.entries(o.units||{})) u[tx+':'+t+'|'+unit]=arr.map(x=>[x.val,x.start||'',x.end,x.fy,x.fp,x.form,x.filed,x.accn,x.frame||'']);
  }
  const allTags=Object.keys(j.facts||{}).reduce((a,tx)=>a+Object.keys(j.facts[tx]).length,0);
  const s=await get('https://data.sec.gov/submissions/CIK'+p+'.json');
  let sub=null;
  if(s.ok){ const q=await s.json(); let f=rows(q.filings.recent);
    for(const fx of (q.filings.files||[])){ if(fx.filingTo<'2008-06-01') continue; const s2=await get('https://data.sec.gov/submissions/'+fx.name); if(s2.ok) f=f.concat(rows(await s2.json())); else window.ERR.push([c,'subpage',s2.status]); }
    sub={n:q.name,fn:(q.formerNames||[]).map(x=>[x.name,x.from,x.to]),t:q.tickers||[],x:q.exchanges||[],sic:q.sic,et:q.entityType,inc:q.stateOfIncorporation,fye:q.fiscalYearEnd,f};
  } else window.ERR.push([c,'sub',s.status]);
  window.R[c]={n:j.entityName,u,nt:allTags,sub};
}
window.runAll=async(ciks,workers=4)=>{ let i=0; const w=async()=>{ while(i<ciks.length){ const c=ciks[i++]; try{ await one(c);}catch(e){window.ERR.push([c,String(e)]);} window.NDONE++; await sleep(150);} }; await Promise.all(Array.from({length:workers},w)); window.DONE=true; };
