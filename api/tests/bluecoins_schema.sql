-- Schema of the Bluecoins tables read by cartos (Bluecoins Room user_version 47).
-- DDL only, no data.

CREATE TABLE `ACCOUNTINGGROUPTABLE` (`accountingGroupTableID` INTEGER PRIMARY KEY AUTOINCREMENT, `accountGroupName` TEXT);

CREATE TABLE `ACCOUNTSTABLE` (`accountsTableID` INTEGER, `accountName` TEXT, `accountTypeID` INTEGER, `accountHidden` INTEGER, `accountCurrency` TEXT, `accountConversionRateNew` REAL, `creditLimit` INTEGER, `cutOffDa` INTEGER, `creditCardDueDate` INTEGER, `cashBasedAccounts` INTEGER, `accountSelectorVisibility` INTEGER, `currencyChanged` INTEGER, `accountsExtraColumnInt1` INTEGER, `accountsExtraColumnInt2` INTEGER, `accountsExtraColumnString1` TEXT, `accountsExtraColumnString2` TEXT, PRIMARY KEY(`accountsTableID`));

CREATE TABLE `ACCOUNTTYPETABLE` (`accountTypeTableID` INTEGER PRIMARY KEY AUTOINCREMENT, `accountTypeName` TEXT, `accountingGroupID` INTEGER);

CREATE TABLE `CATEGORYGROUPTABLE` (`categoryGroupTableID` INTEGER PRIMARY KEY AUTOINCREMENT, `categoryGroupName` TEXT);

CREATE TABLE `CHILDCATEGORYTABLE` (`categoryTableID` INTEGER PRIMARY KEY AUTOINCREMENT, `childCategoryName` TEXT, `budgetAmount` INTEGER, `budgetCustomSetup` TEXT, `budgetEnabledCategoryChild` INTEGER, `budgetPeriod` INTEGER, `childCategoryIcon` TEXT, `categorySelectorVisibility` INTEGER, `parentCategoryID` INTEGER, `categoryExtraColumnInt1` INTEGER, `categoryExtraColumnInt2` INTEGER, `categoryExtraColumnString1` TEXT, `categoryExtraColumnString2` TEXT);

CREATE TABLE `PARENTCATEGORYTABLE` (`parentCategoryTableID` INTEGER, `parentCategoryName` TEXT, `budgetAmountCategoryParent` INTEGER, `budgetEnabledCategoryParent` INTEGER, `categoryGroupID` INTEGER, `budgetPeriodCategoryParent` INTEGER, `budgetCustomSetupParent` TEXT, `categoryParentExtraColumnInt1` INTEGER, `categoryParentExtraColumnInt2` INTEGER, `categoryParentExtraColumnString1` TEXT, `categoryParentExtraColumnString2` TEXT, PRIMARY KEY(`parentCategoryTableID`));

CREATE TABLE `ITEMTABLE` (`itemTableID` INTEGER PRIMARY KEY AUTOINCREMENT, `itemName` TEXT, `itemAutoFillVisibility` INTEGER);

CREATE TABLE `LABELSTABLE` (`labelsTableID` INTEGER PRIMARY KEY AUTOINCREMENT, `labelName` TEXT, `transactionIDLabels` INTEGER);

CREATE TABLE `TRANSACTIONSTABLE` (`transactionsTableID` INTEGER, `itemID` INTEGER, `uidPairID` INTEGER, `amount` INTEGER, `transactionCurrency` TEXT, `conversionRateNew` REAL, `date` TEXT, `transactionTypeID` INTEGER, `categoryID` INTEGER, `accountID` INTEGER, `accountPairID` INTEGER, `notes` TEXT, `status` INTEGER, `accountReference` INTEGER, `deletedTransaction` INTEGER, `newSplitTransactionID` INTEGER, `transferGroupID` INTEGER, `reminderTransaction` INTEGER, `reminderGroupID` INTEGER, `reminderFrequency` INTEGER, `reminderRepeatEvery` INTEGER, `reminderEndingType` INTEGER, `reminderStartDate` TEXT, `reminderEndDate` TEXT, `reminderAfterNoOfOccurences` INTEGER, `reminderAutomaticLogTransaction` INTEGER, `reminderRepeatByDayOfMonth` INTEGER, `reminderExcludeWeekend` INTEGER, `reminderWeekDayMoveSetting` INTEGER, `reminderUnbilled` INTEGER, `creditCardInstallment` INTEGER, `reminderVersion` INTEGER, `dataExtraColumnString1` TEXT, PRIMARY KEY(`transactionsTableID`));

CREATE TABLE `TRANSACTIONTYPETABLE` (`transactionTypeTableID` INTEGER PRIMARY KEY AUTOINCREMENT, `transactionTypeName` TEXT);
