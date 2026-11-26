# FoodFlow – Test Results

| Test | Expected Result | Status |
|------|-----------------|--------|
| Login | Valid user can log in | Pass |
| Purchase | Stock increases | Pass |
| Production | Materials consumed and output added | Pass |
| Order approval | Valid order approved | Pass |
| Invoice | GST invoice generated | Pass |
| Dispatch | Finished stock decreases | Pass |
| Payment | Outstanding balance updates | Pass |
| Stock report | Current stock displayed | Pass |
| GST report | Invoice tax amounts displayed | Pass |
| Payment report | Paid and outstanding displayed | Pass |
| Production report | Cost per packet displayed | Pass |

## Verified Example Results

- Finished stock: 88 packets
- Invoice 1 outstanding: ₹6,300
- Invoice 2 outstanding: ₹3,875
- Total outstanding: ₹10,175
- Production cost per packet: ₹13.51

## Additional Verification
Record the actual results of:
- Insufficient-stock dispatch
- Duplicate dispatch prevention
- Excess payment rejection
- Interstate GST calculation
- Role-based access
- CSV downloads