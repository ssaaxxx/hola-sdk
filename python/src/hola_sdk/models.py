# Auto-generated. Do not edit.

from decimal import Decimal
from typing import Literal, NotRequired, TypedDict

FarmAction = Literal['Open', 'BuySeeds', 'Plant', 'Water', 'Harvest', 'Remove', 'Sell', 'Expand', 'UpgradeSoil', 'AdoptDog', 'UpgradeDog', 'FeedDog', 'Steal', 'EndProtection', 'Follow', 'Unfollow', 'PrepareOrders', 'AcceptOrder', 'ReplaceOrder', 'AbandonOrder', 'DeliverOrder', 'UnlockBreeding', 'StartBreeding', 'CollectBreeding', 'SaveLayout']

FishingAction = Literal['Begin', 'Throw', 'Finish', 'Cancel', 'Sell', 'Lock', 'UpgradeRod']

BadgePageSeriesItemDefinitionTiersItem = TypedDict("BadgePageSeriesItemDefinitionTiersItem", {
    "quality": str,
    "name": str,
    "target": str | int,
})

BadgePageSeriesItemDefinition = TypedDict("BadgePageSeriesItemDefinition", {
    "key": str,
    "name": str,
    "description": str,
    "metric": str,
    "icon": str,
    "enabled": bool,
    "sortOrder": str | int,
    "tiers": list[BadgePageSeriesItemDefinitionTiersItem],
    "revision": str,
})

BadgePageSeriesItemAward = TypedDict("BadgePageSeriesItemAward", {
    "tier": BadgePageSeriesItemDefinitionTiersItem,
    "source": str,
    "acquiredUtc": str,
    "updatedUtc": str,
    "revoked": bool,
    "reason": str,
})

BadgePageSeriesItem = TypedDict("BadgePageSeriesItem", {
    "definition": BadgePageSeriesItemDefinition,
    "progress": str | int | None,
    "award": BadgePageSeriesItemAward | None,
})

BadgePageFeaturedItem = TypedDict("BadgePageFeaturedItem", {
    "seriesKey": str,
    "quality": str | None,
})

BadgePageRecentHistoryItem = TypedDict("BadgePageRecentHistoryItem", {
    "id": str | int,
    "seriesKey": str,
    "seriesName": str,
    "tierName": str,
    "quality": str,
    "action": str,
    "reason": str,
    "createdUtc": str,
})

BadgePage = TypedDict("BadgePage", {
    "userId": str,
    "isSelf": bool,
    "revision": str,
    "series": list[BadgePageSeriesItem],
    "featured": list[BadgePageFeaturedItem],
    "maxFeatured": str | int,
    "recentHistory": list[BadgePageRecentHistoryItem],
})

CheckInBindingItem = TypedDict("CheckInBindingItem", {
    "applicationUserId": str,
    "externalUserId": str,
    "updatedAt": str,
})

CheckInCalendarDaysItem = TypedDict("CheckInCalendarDaysItem", {
    "date": str,
    "fruitCost": str | int,
    "usedTimes": list[str],
})

CheckInCalendar = TypedDict("CheckInCalendar", {
    "serverNow": str,
    "today": str,
    "bound": bool,
    "normalCost": str | int,
    "dailyLimit": str | int,
    "days": list[CheckInCalendarDaysItem],
    "packingFees": list[str | int],
})

CheckInHistoryPageItem = TypedDict("CheckInHistoryPageItem", {
    "id": str,
    "date": str,
    "time": str,
    "isMakeUp": bool,
    "fruitCost": str | int,
    "status": str,
})

CheckInHistoryPage = TypedDict("CheckInHistoryPage", {
    "items": list[CheckInHistoryPageItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
})

MakeUpBatchRequestEntriesItem = TypedDict("MakeUpBatchRequestEntriesItem", {
    "date": str,
    "time": str,
})

MakeUpBatchRequest = TypedDict("MakeUpBatchRequest", {
    "operationId": str,
    "entries": list[MakeUpBatchRequestEntriesItem],
    "expectedTotal": str | int,
})

MakeUpBatchReceiptEntriesItem = TypedDict("MakeUpBatchReceiptEntriesItem", {
    "date": str,
    "time": str,
    "fruitCost": str | int,
    "status": str,
    "error": str | None,
})

MakeUpBatchReceipt = TypedDict("MakeUpBatchReceipt", {
    "operationId": str,
    "entries": list[MakeUpBatchReceiptEntriesItem],
    "packingFee": str | int,
    "total": str | int,
})

CheckInQuote = TypedDict("CheckInQuote", {
    "allowed": bool,
    "targetDate": str,
    "fruitCost": str | int,
    "isMakeUp": bool,
    "error": NotRequired[str | None],
})

CheckInRequest = TypedDict("CheckInRequest", {
    "targetDate": str | None,
    "targetTime": str | None,
    "makeUpConfirmed": bool,
    "operationId": str,
    "expectedFruitCost": str | int,
})

CheckInResult = TypedDict("CheckInResult", {
    "succeeded": bool,
    "fruitCost": str | int,
    "error": NotRequired[str | None],
    "alreadyProcessed": bool,
    "pending": bool,
})

FarmSnapshotRulesLevelsItem = TypedDict("FarmSnapshotRulesLevelsItem", {
    "level": NotRequired[str | int],
    "experience": NotRequired[str | int],
})

FarmSnapshotRulesExpansionsItem = TypedDict("FarmSnapshotRulesExpansionsItem", {
    "slot": NotRequired[str | int],
    "requiredLevel": NotRequired[str | int],
    "price": NotRequired[str | int],
    "enabled": NotRequired[bool],
})

FarmSnapshotRulesSoilsItem = TypedDict("FarmSnapshotRulesSoilsItem", {
    "level": NotRequired[str | int],
    "name": NotRequired[str],
    "requiredLevel": NotRequired[str | int],
    "price": NotRequired[str | int],
    "yieldPercent": NotRequired[str | int],
    "timeReductionPercent": NotRequired[str | int],
})

FarmSnapshotRulesDogsItem = TypedDict("FarmSnapshotRulesDogsItem", {
    "level": NotRequired[str | int],
    "requiredLevel": NotRequired[str | int],
    "price": NotRequired[str | int],
    "catchPercent": NotRequired[str | int],
})

FarmSnapshotRulesCropsItemGrowthStagesItem = TypedDict("FarmSnapshotRulesCropsItemGrowthStagesItem", {
    "fromPercent": NotRequired[str | int],
    "name": NotRequired[str],
    "imagePath": NotRequired[str],
    "imageColumns": NotRequired[str | int],
    "imageRows": NotRequired[str | int],
    "imageIndex": NotRequired[str | int],
})

FarmSnapshotRulesCropsItem = TypedDict("FarmSnapshotRulesCropsItem", {
    "code": NotRequired[str],
    "name": NotRequired[str],
    "description": NotRequired[str],
    "enabled": NotRequired[bool],
    "isSpecial": NotRequired[bool],
    "orderOnly": NotRequired[bool],
    "maxRewardYield": NotRequired[str | int],
    "shopGift": NotRequired[bool],
    "requiredLevel": NotRequired[str | int],
    "growthMinutes": NotRequired[str | int],
    "seedPrice": NotRequired[str | int],
    "yield": NotRequired[str | int],
    "unitPrice": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "stealQuantity": NotRequired[str | int],
    "goldenChancePercent": NotRequired[str | float],
    "imagePath": NotRequired[str],
    "imageColumns": NotRequired[str | int],
    "imageRows": NotRequired[str | int],
    "imageIndex": NotRequired[str | int],
    "growthStages": NotRequired[list[FarmSnapshotRulesCropsItemGrowthStagesItem]],
})

FarmSnapshotRulesOrdersOrdinary = TypedDict("FarmSnapshotRulesOrdersOrdinary", {
    "minimumLevel": NotRequired[str | int],
    "maximumLevel": NotRequired[str | int],
    "cropKinds": NotRequired[str | int],
    "minYieldPercent": NotRequired[str | int],
    "maxYieldPercent": NotRequired[str | int],
    "maxGrowthHours": NotRequired[str | int],
    "bonusMin": NotRequired[str | int],
    "bonusMax": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "cropCodes": NotRequired[list[str]],
})

FarmSnapshotRulesOrdersFeatured = TypedDict("FarmSnapshotRulesOrdersFeatured", {
    "minimumLevel": NotRequired[str | int],
    "maximumLevel": NotRequired[str | int],
    "cropKinds": NotRequired[str | int],
    "minYieldPercent": NotRequired[str | int],
    "maxYieldPercent": NotRequired[str | int],
    "maxGrowthHours": NotRequired[str | int],
    "bonusMin": NotRequired[str | int],
    "bonusMax": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "cropCodes": NotRequired[list[str]],
})

FarmSnapshotRulesOrdersCustomersItem = TypedDict("FarmSnapshotRulesOrdersCustomersItem", {
    "name": NotRequired[str],
    "title": NotRequired[str],
    "message": NotRequired[str],
    "icon": NotRequired[str],
})

FarmSnapshotRulesOrders = TypedDict("FarmSnapshotRulesOrders", {
    "enabled": NotRequired[bool],
    "ordinaryPerDay": NotRequired[str | int],
    "featuredPerDay": NotRequired[str | int],
    "freeReplacements": NotRequired[str | int],
    "seedRewardsEnabled": NotRequired[bool],
    "seedChancePercent": NotRequired[str | int],
    "maxSeedRewardsPerDay": NotRequired[str | int],
    "rewardCrops": NotRequired[list[FarmSnapshotRulesCropsItem]],
    "ordinary": NotRequired[FarmSnapshotRulesOrdersOrdinary],
    "featured": NotRequired[FarmSnapshotRulesOrdersFeatured],
    "customers": NotRequired[list[FarmSnapshotRulesOrdersCustomersItem]],
})

FarmSnapshotRules = TypedDict("FarmSnapshotRules", {
    "enabled": NotRequired[bool],
    "readOnly": NotRequired[bool],
    "purchasesEnabled": NotRequired[bool],
    "theftEnabled": NotRequired[bool],
    "stellarDropEnabled": NotRequired[bool],
    "stellarDropOneIn": NotRequired[str | int],
    "pilotUserIds": NotRequired[list[str]],
    "initialPlots": NotRequired[str | int],
    "newbieProtectionHours": NotRequired[str | int],
    "tutorialSeeds": NotRequired[str | int],
    "breedingUnlockPrice": NotRequired[str | int],
    "breedingFeePercent": NotRequired[str | int],
    "breedingTimePercent": NotRequired[str | int],
    "breedingSuccessPercent": NotRequired[str | int],
    "harvestSeedPercent": NotRequired[str | int],
    "tutorialMinutes": NotRequired[str | int],
    "tutorialYield": NotRequired[str | int],
    "tutorialExperience": NotRequired[str | int],
    "waterTimes": NotRequired[str | int],
    "waterReductionPercent": NotRequired[str | int],
    "waterMaxReductionPercent": NotRequired[str | int],
    "allowNeighborWater": NotRequired[bool],
    "theftPercent": NotRequired[str | int],
    "matureProtectionMinutes": NotRequired[str | int],
    "theftDailyAttempts": NotRequired[str | int],
    "theftPerFarmAttempts": NotRequired[str | int],
    "theftDailyValue": NotRequired[str | int],
    "theftMinLevel": NotRequired[str | int],
    "catchFine": NotRequired[str | int],
    "catchCooldownMinutes": NotRequired[str | int],
    "dogFoodPrice": NotRequired[str | int],
    "dogFoodHours": NotRequired[str | int],
    "dogMaxHours": NotRequired[str | int],
    "dogMaxCatchPercent": NotRequired[str | int],
    "dogImage": NotRequired[str],
    "levels": NotRequired[list[FarmSnapshotRulesLevelsItem]],
    "expansions": NotRequired[list[FarmSnapshotRulesExpansionsItem]],
    "soils": NotRequired[list[FarmSnapshotRulesSoilsItem]],
    "dogs": NotRequired[list[FarmSnapshotRulesDogsItem]],
    "crops": NotRequired[list[FarmSnapshotRulesCropsItem]],
    "orders": NotRequired[FarmSnapshotRulesOrders],
})

FarmSnapshotPlotsItemCrop = TypedDict("FarmSnapshotPlotsItemCrop", {
    "code": NotRequired[str],
    "name": NotRequired[str],
    "description": NotRequired[str],
    "enabled": NotRequired[bool],
    "isSpecial": NotRequired[bool],
    "orderOnly": NotRequired[bool],
    "maxRewardYield": NotRequired[str | int],
    "shopGift": NotRequired[bool],
    "requiredLevel": NotRequired[str | int],
    "growthMinutes": NotRequired[str | int],
    "seedPrice": NotRequired[str | int],
    "yield": NotRequired[str | int],
    "unitPrice": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "stealQuantity": NotRequired[str | int],
    "goldenChancePercent": NotRequired[str | float],
    "imagePath": NotRequired[str],
    "imageColumns": NotRequired[str | int],
    "imageRows": NotRequired[str | int],
    "imageIndex": NotRequired[str | int],
    "growthStages": NotRequired[list[FarmSnapshotRulesCropsItemGrowthStagesItem]],
})

FarmSnapshotPlotsItem = TypedDict("FarmSnapshotPlotsItem", {
    "slot": str | int,
    "soilLevel": str | int,
    "unlocked": bool,
    "expandPrice": str | int,
    "expandLevel": str | int,
    "seasonId": str | None,
    "crop": FarmSnapshotPlotsItemCrop | None,
    "plantedUtc": str | None,
    "matureUtc": str | None,
    "protectedUntilUtc": str | None,
    "yield": str | int,
    "stolen": str | int,
    "waterCount": str | int,
    "maxWaters": str | int,
    "attempted": bool,
    "canSteal": bool,
    "stealBlockedReason": str | None,
    "stealBlockedCode": NotRequired[str | None],
    "stealableQuantity": NotRequired[str | int],
})

FarmSnapshotSeedsItemBreeding = TypedDict("FarmSnapshotSeedsItemBreeding", {
    "version": str | int,
    "basisPrice": str | int,
    "usesHarvestValue": bool,
    "fee": str | int,
    "durationSeconds": str | int,
    "successPercent": str | int,
})

FarmSnapshotSeedsItem = TypedDict("FarmSnapshotSeedsItem", {
    "id": str,
    "crop": FarmSnapshotPlotsItemCrop,
    "quantity": str | int,
    "tutorial": bool,
    "version": str | int,
    "breeding": NotRequired[FarmSnapshotSeedsItemBreeding | None],
})

FarmSnapshotProduceItem = TypedDict("FarmSnapshotProduceItem", {
    "id": str,
    "crop": FarmSnapshotPlotsItemCrop,
    "quantity": str | int,
    "costRemaining": str | int,
    "stolen": bool,
    "version": str | int,
})

FarmSnapshotGoldensItem = TypedDict("FarmSnapshotGoldensItem", {
    "code": str,
    "crop": FarmSnapshotPlotsItemCrop,
    "count": str | int,
    "firstUtc": str,
    "lastUtc": str,
})

FarmSnapshotBreedingRoomJob = TypedDict("FarmSnapshotBreedingRoomJob", {
    "id": str,
    "seedBatchId": str,
    "crop": FarmSnapshotPlotsItemCrop,
    "startedUtc": str,
    "readyUtc": str,
    "quote": FarmSnapshotSeedsItemBreeding,
})

FarmSnapshotBreedingRoom = TypedDict("FarmSnapshotBreedingRoom", {
    "unlocked": bool,
    "job": FarmSnapshotBreedingRoomJob | None,
})

FarmSnapshotLayoutDecorationsItem = TypedDict("FarmSnapshotLayoutDecorationsItem", {
    "code": str,
    "cell": str | int,
})

FarmSnapshotLayoutCatalogItem = TypedDict("FarmSnapshotLayoutCatalogItem", {
    "code": str,
    "name": str,
    "price": str | int,
    "owned": bool,
})

FarmSnapshotLayout = TypedDict("FarmSnapshotLayout", {
    "revision": str | None,
    "plotCells": list[str | int],
    "decorations": list[FarmSnapshotLayoutDecorationsItem],
    "nextCell": str | int | None,
    "catalog": list[FarmSnapshotLayoutCatalogItem] | None,
})

FarmSnapshot = TypedDict("FarmSnapshot", {
    "serverUtc": str,
    "version": str | int,
    "rules": FarmSnapshotRules,
    "opened": bool,
    "isOwner": bool,
    "ownerId": str | None,
    "ownerName": str,
    "level": str | int,
    "experience": str | int,
    "nextLevelExperience": str | int | None,
    "balance": int | Decimal | str | None,
    "protectionUntilUtc": str | None,
    "dogLevel": str | int,
    "dogFedUntilUtc": str | None,
    "dogCatchPercent": str | int,
    "dailyTheftAttempts": str | int,
    "dailyTheftValue": str | int,
    "following": bool,
    "plots": list[FarmSnapshotPlotsItem],
    "seeds": list[FarmSnapshotSeedsItem],
    "produce": list[FarmSnapshotProduceItem],
    "goldens": list[FarmSnapshotGoldensItem],
    "breedingRoom": NotRequired[FarmSnapshotBreedingRoom | None],
    "layout": NotRequired[FarmSnapshotLayout | None],
})

FarmAtlasViewEntriesItem = TypedDict("FarmAtlasViewEntriesItem", {
    "crop": FarmSnapshotRulesCropsItem,
    "source": str,
    "harvested": bool,
})

FarmAtlasView = TypedDict("FarmAtlasView", {
    "version": str | int,
    "entries": list[FarmAtlasViewEntriesItem],
})

FarmCommandSaleGroup = TypedDict("FarmCommandSaleGroup", {
    "cropCode": str,
    "unitPrice": str | int,
    "stolen": bool,
    "all": NotRequired[bool],
})

FarmCommandExpectedSale = TypedDict("FarmCommandExpectedSale", {
    "quantity": str | int,
    "amount": str | int,
})

FarmCommandLayoutPurchasesItem = TypedDict("FarmCommandLayoutPurchasesItem", {
    "code": str,
    "price": str | int,
})

FarmCommandLayout = TypedDict("FarmCommandLayout", {
    "revision": str,
    "plotCells": list[str | int],
    "decorations": list[FarmSnapshotLayoutDecorationsItem],
    "purchases": list[FarmCommandLayoutPurchasesItem],
})

FarmCommand = TypedDict("FarmCommand", {
    "operationId": str,
    "version": NotRequired[str | int],
    "action": FarmAction,
    "targetUserId": NotRequired[str | None],
    "itemId": NotRequired[str | None],
    "cropCode": NotRequired[str | None],
    "saleGroup": NotRequired[FarmCommandSaleGroup | None],
    "sellAll": NotRequired[bool],
    "expectedSale": NotRequired[FarmCommandExpectedSale | None],
    "expectedCatchPercent": NotRequired[str | int | None],
    "expectedLevel": NotRequired[str | int | None],
    "preserveOrderProduce": NotRequired[bool],
    "slots": NotRequired[list[str | int]],
    "itemIds": NotRequired[list[str]],
    "quantity": NotRequired[str | int],
    "layout": NotRequired[FarmCommandLayout | None],
})

FarmResultBadge = TypedDict("FarmResultBadge", {
    "seriesKey": str,
    "name": str,
    "description": str,
    "icon": str,
    "quality": str,
    "acquiredUtc": str,
})

FarmResultBreedingJob = TypedDict("FarmResultBreedingJob", {
    "id": str,
    "seedBatchId": str,
    "crop": FarmSnapshotRulesCropsItem,
    "startedUtc": str,
    "readyUtc": str,
    "quote": FarmSnapshotSeedsItemBreeding,
})

FarmResultSeedDropsItem = TypedDict("FarmResultSeedDropsItem", {
    "seedBatchId": str,
    "cropCode": str,
    "name": str,
    "quantity": str | int,
})

FarmResultOrderReceiptItemCrop = TypedDict("FarmResultOrderReceiptItemCrop", {
    "code": NotRequired[str],
    "name": NotRequired[str],
    "description": NotRequired[str],
    "enabled": NotRequired[bool],
    "isSpecial": NotRequired[bool],
    "orderOnly": NotRequired[bool],
    "maxRewardYield": NotRequired[str | int],
    "shopGift": NotRequired[bool],
    "requiredLevel": NotRequired[str | int],
    "growthMinutes": NotRequired[str | int],
    "seedPrice": NotRequired[str | int],
    "yield": NotRequired[str | int],
    "unitPrice": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "stealQuantity": NotRequired[str | int],
    "goldenChancePercent": NotRequired[str | float],
    "imagePath": NotRequired[str],
    "imageColumns": NotRequired[str | int],
    "imageRows": NotRequired[str | int],
    "imageIndex": NotRequired[str | int],
    "growthStages": NotRequired[list[FarmSnapshotRulesCropsItemGrowthStagesItem]],
})

FarmResultOrderReceiptItem = TypedDict("FarmResultOrderReceiptItem", {
    "crop": FarmResultOrderReceiptItemCrop,
    "quantity": str | int,
    "owned": str | int,
})

FarmResultOrderReceiptRewardCropsItem = TypedDict("FarmResultOrderReceiptRewardCropsItem", {
    "code": str,
    "name": str,
    "imagePath": str,
    "imageColumns": str | int,
    "imageRows": str | int,
    "imageIndex": str | int,
})

FarmResultOrderReceipt = TypedDict("FarmResultOrderReceipt", {
    "id": str,
    "slot": str | int,
    "status": str,
    "customer": FarmSnapshotRulesOrdersCustomersItem,
    "featured": bool,
    "bonus": str | int,
    "experience": str | int,
    "items": list[FarmResultOrderReceiptItem],
    "canDeliver": bool,
    "saleValue": str | int,
    "createdUtc": str,
    "acceptedUtc": str | None,
    "completedUtc": str | None,
    "seedChancePercent": str | float,
    "rewardSeed": FarmResultOrderReceiptItemCrop | None,
    "rewardSeedValue": str | int,
    "rewardCrops": NotRequired[list[FarmResultOrderReceiptRewardCropsItem]],
})

FarmResultLayoutReceipt = TypedDict("FarmResultLayoutReceipt", {
    "operationId": str,
    "revision": str,
    "purchases": list[FarmCommandLayoutPurchasesItem],
    "cost": str | int,
})

FarmResult = TypedDict("FarmResult", {
    "succeeded": bool,
    "message": str,
    "balance": NotRequired[int | Decimal | str],
    "quantity": NotRequired[str | int],
    "profit": NotRequired[str | int],
    "caught": NotRequired[bool],
    "alreadyProcessed": NotRequired[bool],
    "badge": NotRequired[FarmResultBadge | None],
    "seedBatchId": NotRequired[str | None],
    "breedingJob": NotRequired[FarmResultBreedingJob | None],
    "seedDrops": NotRequired[list[FarmResultSeedDropsItem]],
    "saleAmount": NotRequired[str | int | None],
    "orderReceipt": NotRequired[FarmResultOrderReceipt | None],
    "replacementOrderId": NotRequired[str | None],
    "layoutReceipt": NotRequired[FarmResultLayoutReceipt | None],
    "retryable": NotRequired[bool],
})

FarmInventoryPageSeedsItem = TypedDict("FarmInventoryPageSeedsItem", {
    "id": str,
    "crop": FarmSnapshotRulesCropsItem,
    "quantity": str | int,
    "tutorial": bool,
    "version": str | int,
    "breeding": NotRequired[FarmSnapshotSeedsItemBreeding | None],
})

FarmInventoryPageProduceItemCrop = TypedDict("FarmInventoryPageProduceItemCrop", {
    "code": NotRequired[str],
    "name": NotRequired[str],
    "description": NotRequired[str],
    "enabled": NotRequired[bool],
    "isSpecial": NotRequired[bool],
    "orderOnly": NotRequired[bool],
    "maxRewardYield": NotRequired[str | int],
    "shopGift": NotRequired[bool],
    "requiredLevel": NotRequired[str | int],
    "growthMinutes": NotRequired[str | int],
    "seedPrice": NotRequired[str | int],
    "yield": NotRequired[str | int],
    "unitPrice": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "stealQuantity": NotRequired[str | int],
    "goldenChancePercent": NotRequired[str | float],
    "imagePath": NotRequired[str],
    "imageColumns": NotRequired[str | int],
    "imageRows": NotRequired[str | int],
    "imageIndex": NotRequired[str | int],
    "growthStages": NotRequired[list[FarmSnapshotRulesCropsItemGrowthStagesItem]],
})

FarmInventoryPageProduceItem = TypedDict("FarmInventoryPageProduceItem", {
    "id": str,
    "crop": FarmInventoryPageProduceItemCrop,
    "quantity": str | int,
    "costRemaining": str | int,
    "stolen": bool,
    "version": str | int,
})

FarmInventoryPageProduceGroupsItem = TypedDict("FarmInventoryPageProduceGroupsItem", {
    "crop": FarmInventoryPageProduceItemCrop,
    "quantity": str | int,
    "stolen": bool,
    "reservedQuantity": NotRequired[str | int],
})

FarmInventoryPage = TypedDict("FarmInventoryPage", {
    "seeds": list[FarmInventoryPageSeedsItem],
    "produce": list[FarmInventoryPageProduceItem],
    "seedTotal": str | int,
    "produceTotal": str | int,
    "page": str | int,
    "produceGroups": NotRequired[list[FarmInventoryPageProduceGroupsItem]],
    "produceGroupTotal": NotRequired[str | int],
    "orderNeeds": NotRequired[dict[str, str | int]],
})

FarmLogsItem = TypedDict("FarmLogsItem", {
    "id": str | int,
    "kind": str,
    "text": str,
    "createdUtc": str,
    "perspective": NotRequired[str | None],
})

FarmLogs = TypedDict("FarmLogs", {
    "items": list[FarmLogsItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
})

FarmNeighborsItem = TypedDict("FarmNeighborsItem", {
    "userId": str,
    "name": str,
    "avatar": str,
    "level": str | int,
    "plotCount": str | int,
    "matureCount": str | int,
    "following": bool,
})

FarmNeighbors = TypedDict("FarmNeighbors", {
    "items": list[FarmNeighborsItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
})

FarmOrderPageItemItem = TypedDict("FarmOrderPageItemItem", {
    "crop": FarmSnapshotRulesCropsItem,
    "quantity": str | int,
    "owned": str | int,
})

FarmOrderPageItemRewardSeed = TypedDict("FarmOrderPageItemRewardSeed", {
    "code": NotRequired[str],
    "name": NotRequired[str],
    "description": NotRequired[str],
    "enabled": NotRequired[bool],
    "isSpecial": NotRequired[bool],
    "orderOnly": NotRequired[bool],
    "maxRewardYield": NotRequired[str | int],
    "shopGift": NotRequired[bool],
    "requiredLevel": NotRequired[str | int],
    "growthMinutes": NotRequired[str | int],
    "seedPrice": NotRequired[str | int],
    "yield": NotRequired[str | int],
    "unitPrice": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "stealQuantity": NotRequired[str | int],
    "goldenChancePercent": NotRequired[str | float],
    "imagePath": NotRequired[str],
    "imageColumns": NotRequired[str | int],
    "imageRows": NotRequired[str | int],
    "imageIndex": NotRequired[str | int],
    "growthStages": NotRequired[list[FarmSnapshotRulesCropsItemGrowthStagesItem]],
})

FarmOrderPageItem = TypedDict("FarmOrderPageItem", {
    "id": str,
    "slot": str | int,
    "status": str,
    "customer": FarmSnapshotRulesOrdersCustomersItem,
    "featured": bool,
    "bonus": str | int,
    "experience": str | int,
    "items": list[FarmOrderPageItemItem],
    "canDeliver": bool,
    "saleValue": str | int,
    "createdUtc": str,
    "acceptedUtc": str | None,
    "completedUtc": str | None,
    "seedChancePercent": str | float,
    "rewardSeed": FarmOrderPageItemRewardSeed | None,
    "rewardSeedValue": str | int,
    "rewardCrops": NotRequired[list[FarmResultOrderReceiptRewardCropsItem]],
})

FarmOrderPage = TypedDict("FarmOrderPage", {
    "version": str | int,
    "serverUtc": str,
    "opened": bool,
    "enabled": bool,
    "needsRefresh": bool,
    "slots": str | int,
    "replacementsLeft": str | int,
    "completedToday": str | int,
    "completedTotal": str | int,
    "nextRefreshUtc": str,
    "items": list[FarmOrderPageItem],
    "seedRewardsLeft": str | int,
})

FarmOrderHistoryItemRewardSeed = TypedDict("FarmOrderHistoryItemRewardSeed", {
    "code": NotRequired[str],
    "name": NotRequired[str],
    "description": NotRequired[str],
    "enabled": NotRequired[bool],
    "isSpecial": NotRequired[bool],
    "orderOnly": NotRequired[bool],
    "maxRewardYield": NotRequired[str | int],
    "shopGift": NotRequired[bool],
    "requiredLevel": NotRequired[str | int],
    "growthMinutes": NotRequired[str | int],
    "seedPrice": NotRequired[str | int],
    "yield": NotRequired[str | int],
    "unitPrice": NotRequired[str | int],
    "experience": NotRequired[str | int],
    "stealQuantity": NotRequired[str | int],
    "goldenChancePercent": NotRequired[str | float],
    "imagePath": NotRequired[str],
    "imageColumns": NotRequired[str | int],
    "imageRows": NotRequired[str | int],
    "imageIndex": NotRequired[str | int],
    "growthStages": NotRequired[list[FarmSnapshotRulesCropsItemGrowthStagesItem]],
})

FarmOrderHistoryItem = TypedDict("FarmOrderHistoryItem", {
    "id": str,
    "slot": str | int,
    "status": str,
    "customer": FarmSnapshotRulesOrdersCustomersItem,
    "featured": bool,
    "bonus": str | int,
    "experience": str | int,
    "items": list[FarmOrderPageItemItem],
    "canDeliver": bool,
    "saleValue": str | int,
    "createdUtc": str,
    "acceptedUtc": str | None,
    "completedUtc": str | None,
    "seedChancePercent": str | float,
    "rewardSeed": FarmOrderHistoryItemRewardSeed | None,
    "rewardSeedValue": str | int,
    "rewardCrops": NotRequired[list[FarmResultOrderReceiptRewardCropsItem]],
})

FarmOrderHistory = TypedDict("FarmOrderHistory", {
    "items": list[FarmOrderHistoryItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
})

FishingHomeRulesBaitsItem = TypedDict("FishingHomeRulesBaitsItem", {
    "code": str,
    "name": str,
    "price": str | int,
    "preference": str,
    "description": str,
})

FishingHomeRulesRodsItem = TypedDict("FishingHomeRulesRodsItem", {
    "level": str | int,
    "name": str,
    "requiredLevel": str | int,
    "price": str | int,
    "control": str | int,
})

FishingHomeRulesRegionsItemWindowsItem = TypedDict("FishingHomeRulesRegionsItemWindowsItem", {
    "startMinute": str | int,
    "endMinute": str | int,
})

FishingHomeRulesRegionsItemSpotsItem = TypedDict("FishingHomeRulesRegionsItemSpotsItem", {
    "code": str,
    "name": str,
    "description": str,
    "specialFish": list[str],
})

FishingHomeRulesRegionsItem = TypedDict("FishingHomeRulesRegionsItem", {
    "code": str,
    "name": str,
    "description": str,
    "requiredLevel": str | int,
    "theme": str,
    "windows": list[FishingHomeRulesRegionsItemWindowsItem],
    "days": list[str | int],
    "spots": list[FishingHomeRulesRegionsItemSpotsItem],
    "enabled": NotRequired[bool],
})

FishingHomeRulesFishItem = TypedDict("FishingHomeRulesFishItem", {
    "code": str,
    "name": str,
    "region": str,
    "rarity": str,
    "temperament": str,
    "lengthMm": str | int,
    "weightGrams": str | int,
    "basePrice": str | int,
    "weight": str | int,
    "color": str,
    "shape": str | int,
    "enabled": bool,
})

FishingHomeRules = TypedDict("FishingHomeRules", {
    "enabled": NotRequired[bool],
    "stellarDropEnabled": NotRequired[bool],
    "stellarDropOneIn": NotRequired[str | int],
    "patienceCapacity": NotRequired[str | int],
    "recoveryMinutes": NotRequired[str | int],
    "biteWindowMs": NotRequired[str | int],
    "fightTicks": NotRequired[str | int],
    "priceMinPercent": NotRequired[str | int],
    "priceMaxPercent": NotRequired[str | int],
    "baits": NotRequired[list[FishingHomeRulesBaitsItem]],
    "rods": NotRequired[list[FishingHomeRulesRodsItem]],
    "levels": NotRequired[list[str | int]],
    "regions": NotRequired[list[FishingHomeRulesRegionsItem]],
    "fish": NotRequired[list[FishingHomeRulesFishItem]],
})

FishingHomeRegionsItemRegion = TypedDict("FishingHomeRegionsItemRegion", {
    "code": str,
    "name": str,
    "description": str,
    "requiredLevel": str | int,
    "theme": str,
    "windows": list[FishingHomeRulesRegionsItemWindowsItem],
    "days": list[str | int],
    "spots": list[FishingHomeRulesRegionsItemSpotsItem],
    "enabled": NotRequired[bool],
})

FishingHomeRegionsItem = TypedDict("FishingHomeRegionsItem", {
    "region": FishingHomeRegionsItemRegion,
    "open": bool,
    "nextChangeUtc": str | None,
})

FishingHomeSessionFight = TypedDict("FishingHomeSessionFight", {
    "maxTicks": str | int,
    "control": str | int,
    "difficulty": str | int,
    "pattern": str | int,
    "seed": str | int,
    "initialProgress": str | int,
})

FishingHomeSessionCatch = TypedDict("FishingHomeSessionCatch", {
    "id": str,
    "fish": FishingHomeRulesFishItem,
    "lengthMm": str | int,
    "weightGrams": str | int,
    "price": str | int,
    "locked": bool,
    "sold": bool,
    "caughtUtc": str,
})

FishingHomeSession = TypedDict("FishingHomeSession", {
    "id": str,
    "status": str,
    "practice": bool,
    "region": str,
    "spot": str,
    "bait": str,
    "version": str | int,
    "createdUtc": str,
    "thrownUtc": str | None,
    "aimTarget": str | int,
    "accuracy": str | int,
    "biteAfterMs": str | int,
    "biteWindowMs": str | int,
    "fight": FishingHomeSessionFight | None,
    "catch": FishingHomeSessionCatch | None,
    "message": str,
})

FishingHome = TypedDict("FishingHome", {
    "version": str | int,
    "serverUtc": str,
    "level": str | int,
    "experience": str | int,
    "nextExperience": str | int | None,
    "rodLevel": str | int,
    "patience": str | int,
    "nextPatienceUtc": str | None,
    "balance": int | Decimal | str,
    "rules": FishingHomeRules,
    "regions": list[FishingHomeRegionsItem],
    "session": FishingHomeSession | None,
    "giftStock": NotRequired[dict[str, str | int]],
    "specialBait": NotRequired[FishingHomeRulesBaitsItem | None],
})

FishingCollectionItem = TypedDict("FishingCollectionItem", {
    "fish": FishingHomeRulesFishItem,
    "count": str | int,
    "maxLengthMm": str | int,
    "maxWeightGrams": str | int,
    "firstCaughtUtc": str | None,
})

FishingCollection = TypedDict("FishingCollection", {
    "items": list[FishingCollectionItem],
    "totalCaught": str | int,
    "discovered": str | int,
})

FishingCommandInputsItem = TypedDict("FishingCommandInputsItem", {
    "tick": str | int,
    "held": bool,
})

FishingCommandExpectedSale = TypedDict("FishingCommandExpectedSale", {
    "quantity": str | int,
    "amount": str | int,
})

FishingCommand = TypedDict("FishingCommand", {
    "operationId": str,
    "action": FishingAction,
    "version": NotRequired[str | int],
    "id": NotRequired[str | None],
    "region": NotRequired[str | None],
    "spot": NotRequired[str | None],
    "bait": NotRequired[str | None],
    "practice": NotRequired[bool],
    "chargeTicks": NotRequired[str | int],
    "hookAtMs": NotRequired[str | int],
    "durationTicks": NotRequired[str | int],
    "inputs": NotRequired[list[FishingCommandInputsItem]],
    "locked": NotRequired[bool],
    "sellAll": NotRequired[bool],
    "expectedSale": NotRequired[FishingCommandExpectedSale | None],
    "expectedLevel": NotRequired[str | int | None],
})

FishingResultCatch = TypedDict("FishingResultCatch", {
    "id": str,
    "fish": FishingHomeRulesFishItem,
    "lengthMm": str | int,
    "weightGrams": str | int,
    "price": str | int,
    "locked": bool,
    "sold": bool,
    "caughtUtc": str,
})

FishingResult = TypedDict("FishingResult", {
    "succeeded": bool,
    "message": str,
    "session": NotRequired[FishingHomeSession | None],
    "catch": NotRequired[FishingResultCatch | None],
    "balance": NotRequired[int | Decimal | str],
    "alreadyProcessed": NotRequired[bool],
    "badge": NotRequired[FarmResultBadge | None],
})

FishingHistoryItem = TypedDict("FishingHistoryItem", {
    "id": str,
    "region": str,
    "spot": str,
    "practice": bool,
    "status": str,
    "message": str,
    "createdUtc": str,
    "catch": FishingHomeSessionCatch | None,
})

FishingHistory = TypedDict("FishingHistory", {
    "items": list[FishingHistoryItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
})

FishingInventory = TypedDict("FishingInventory", {
    "items": list[FishingHomeSessionCatch],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
    "sellableCount": str | int,
    "sellableValue": str | int,
})

FishingLeaderboardItemRecord = TypedDict("FishingLeaderboardItemRecord", {
    "lengthMm": str | int,
    "weightGrams": str | int,
    "region": str,
    "spot": str,
    "caughtUtc": str,
})

FishingLeaderboardItem = TypedDict("FishingLeaderboardItem", {
    "userId": str,
    "displayName": str,
    "avatarKey": str,
    "score": str | int,
    "rank": str | int | None,
    "isSelf": bool,
    "record": FishingLeaderboardItemRecord | None,
})

FishingLeaderboardMe = TypedDict("FishingLeaderboardMe", {
    "userId": str,
    "displayName": str,
    "avatarKey": str,
    "score": str | int,
    "rank": str | int | None,
    "isSelf": bool,
    "record": FishingLeaderboardItemRecord | None,
})

FishingLeaderboard = TypedDict("FishingLeaderboard", {
    "board": str,
    "metric": str,
    "period": str,
    "fish": FishingHomeRulesFishItem | None,
    "items": list[FishingLeaderboardItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
    "me": FishingLeaderboardMe,
    "canRank": bool,
    "updatedUtc": str,
})

FishingKingsItem = TypedDict("FishingKingsItem", {
    "fish": FishingHomeRulesFishItem,
    "champion": FishingLeaderboardItem | None,
    "jointChampions": str | int,
})

FishingKingsRegionsItemSpotsItem = TypedDict("FishingKingsRegionsItemSpotsItem", {
    "code": str,
    "name": str,
})

FishingKingsRegionsItem = TypedDict("FishingKingsRegionsItem", {
    "code": str,
    "name": str,
    "spots": list[FishingKingsRegionsItemSpotsItem],
})

FishingKings = TypedDict("FishingKings", {
    "metric": str,
    "period": str,
    "items": list[FishingKingsItem],
    "updatedUtc": str,
    "regions": list[FishingKingsRegionsItem],
})

FruitBalance = TypedDict("FruitBalance", {
    "balance": int | Decimal | str,
})

CollectionOrderView = TypedDict("CollectionOrderView", {
    "orderNo": str,
    "code": str,
    "amount": int | Decimal | str,
    "purpose": str,
    "recipientId": str,
    "recipientName": str,
    "status": str,
    "createdAt": str,
    "expiresAt": str,
    "paidAt": str | None,
})

CollectionOrderRequest = TypedDict("CollectionOrderRequest", {
    "orderNo": str,
    "amount": int | Decimal | str,
    "purpose": str,
})

CollectionResultOrder = TypedDict("CollectionResultOrder", {
    "orderNo": str,
    "code": str,
    "amount": int | Decimal | str,
    "purpose": str,
    "recipientId": str,
    "recipientName": str,
    "status": str,
    "createdAt": str,
    "expiresAt": str,
    "paidAt": str | None,
})

CollectionResult = TypedDict("CollectionResult", {
    "succeeded": bool,
    "message": str,
    "order": NotRequired[CollectionResultOrder | None],
})

DailyCultivationResult = TypedDict("DailyCultivationResult", {
    "succeeded": bool,
    "alreadyCultivated": bool,
    "dailyReward": str | int,
    "weeklyBonus": str | int,
    "monthlyBonus": str | int,
    "consecutiveDays": str | int,
    "balance": int | Decimal | str,
    "error": NotRequired[str | None],
    "reward": NotRequired[str | int],
})

FruitStatementItem = TypedDict("FruitStatementItem", {
    "id": str,
    "amount": int | Decimal | str,
    "balanceAfter": int | Decimal | str,
    "sourceApplication": str,
    "externalOperationId": str,
    "description": str,
    "createdAt": str,
    "sourceDisplayName": NotRequired[str | None],
})

FruitStatement = TypedDict("FruitStatement", {
    "items": list[FruitStatementItem],
    "nextCursor": str | None,
    "income": int | Decimal | str,
    "expense": int | Decimal | str,
    "snapshot": str,
})

FruitWalletCultivation = TypedDict("FruitWalletCultivation", {
    "cultivatedToday": bool,
    "consecutiveDays": str | int,
    "dailyReward": str | int,
    "weeklyBonus": str | int,
    "monthlyBonus": str | int,
    "reward": NotRequired[str | int],
})

FruitWalletRulesDailyRewardsItem = TypedDict("FruitWalletRulesDailyRewardsItem", {
    "minimumConsecutiveDays": NotRequired[str | int],
    "amount": NotRequired[str | int],
})

FruitWalletRules = TypedDict("FruitWalletRules", {
    "dailyRewards": NotRequired[list[FruitWalletRulesDailyRewardsItem]],
    "weeklyFullAttendanceReward": NotRequired[str | int],
    "monthlyFullAttendanceReward": NotRequired[str | int],
    "firstDayOfWeek": NotRequired[Literal[0, 1, 2, 3, 4, 5, 6]],
})

FruitWallet = TypedDict("FruitWallet", {
    "balance": int | Decimal | str,
    "cultivation": FruitWalletCultivation,
    "transactions": list[FruitStatementItem],
    "rules": FruitWalletRules,
})

BistroHomeTicketsItem = TypedDict("BistroHomeTicketsItem", {
    "id": str,
    "guest": str,
    "mood": str,
    "dish": str,
    "status": str,
    "offer": str,
    "startedUtc": str | None,
    "price": str | int,
    "cost": str | int,
    "ownValue": str | int,
    "quality": str | None,
    "tip": str | int,
    "hot": bool,
    "line": str | int,
})

BistroHomeDishesItemIngredientsItem = TypedDict("BistroHomeDishesItemIngredientsItem", {
    "code": str,
    "name": str,
    "source": str,
    "marketPrice": str | int,
    "available": str | int,
    "lotId": str | None,
    "saleValue": str | int | None,
})

BistroHomeDishesItem = TypedDict("BistroHomeDishesItem", {
    "code": str,
    "name": str,
    "price": str | int,
    "margin": str | int,
    "ingredients": list[BistroHomeDishesItemIngredientsItem],
})

BistroHomeSkill = TypedDict("BistroHomeSkill", {
    "level": str | int,
    "served": str | int,
    "untilNext": str | int | None,
    "bandPercent": str | int,
})

BistroHomeHeat = TypedDict("BistroHomeHeat", {
    "warmupMs": str | int,
    "tickMs": str | int,
    "hotMs": str | int,
    "targets": list[str | int],
})

BistroHomeMemoriesItem = TypedDict("BistroHomeMemoriesItem", {
    "guest": str,
    "metOn": str,
    "servedOn": str | None,
    "firstLine": NotRequired[str | int],
})

BistroHomePlay = TypedDict("BistroHomePlay", {
    "regularCount": str | int,
    "rarePercent": str | int,
    "promotions": list[str | int],
    "baseBand": str | int,
    "bandStep": str | int,
})

BistroHomeScriptsItemOrder = TypedDict("BistroHomeScriptsItemOrder", {
    "dish": str,
    "opening": list[str],
    "clue": str,
    "flavor": str,
    "advice": str,
})

BistroHomeScriptsItemVoice = TypedDict("BistroHomeScriptsItemVoice", {
    "exchanges": list[str],
    "wrong": list[str],
    "hint": str,
    "confirmed": str,
    "cooking": str,
    "hurry": str,
    "late": str,
    "ordinary": str,
    "good": str,
    "great": str,
    "farewell": str,
    "reunion": str | None,
})

BistroHomeScriptsItem = TypedDict("BistroHomeScriptsItem", {
    "ticketId": str,
    "order": BistroHomeScriptsItemOrder | None,
    "voice": BistroHomeScriptsItemVoice,
})

BistroHome = TypedDict("BistroHome", {
    "serverUtc": str,
    "day": str,
    "balance": int | Decimal | str,
    "tickets": list[BistroHomeTicketsItem],
    "dishes": list[BistroHomeDishesItem],
    "unlocked": list[str],
    "openingGift": bool,
    "skill": BistroHomeSkill,
    "heat": BistroHomeHeat | None,
    "memories": list[BistroHomeMemoriesItem],
    "play": NotRequired[BistroHomePlay | None],
    "scripts": NotRequired[list[BistroHomeScriptsItem] | None],
    "rareRegistered": NotRequired[bool],
})

BistroCommand = TypedDict("BistroCommand", {
    "operationId": str,
    "action": str,
    "target": str,
    "offer": NotRequired[str | None],
    "lots": NotRequired[list[str]],
    "dish": NotRequired[str | None],
    "heatChanges": NotRequired[list[str | int]],
})

BistroResult = TypedDict("BistroResult", {
    "succeeded": bool,
    "message": str,
    "alreadyProcessed": NotRequired[bool],
})

DrawingRoomSummary = TypedDict("DrawingRoomSummary", {
    "id": str,
    "name": str,
    "mode": str,
    "phase": str,
    "players": str | int,
    "minimumPlayers": str | int,
    "joined": bool,
    "isHost": bool,
    "canRejoin": bool,
    "wordPackName": str,
    "difficultyName": str,
})

CreateDrawingRoom = TypedDict("CreateDrawingRoom", {
    "operationId": str,
    "name": str,
    "mode": str,
    "drawingSeconds": NotRequired[str | int],
    "rounds": NotRequired[str | int],
    "wordPack": NotRequired[str],
    "difficulty": NotRequired[str],
})

DrawingRoomViewPlayersItem = TypedDict("DrawingRoomViewPlayersItem", {
    "userId": str,
    "name": str,
    "avatar": str,
    "ready": bool,
    "left": bool,
    "online": bool,
    "score": str | int,
    "submitted": bool,
    "place": NotRequired[str | int | None],
})

DrawingRoomViewChatItem = TypedDict("DrawingRoomViewChatItem", {
    "id": str,
    "userId": str,
    "name": str,
    "text": str,
    "correct": bool,
    "createdUtc": str,
})

DrawingRoomViewAlbumsItemEntriesItem = TypedDict("DrawingRoomViewAlbumsItemEntriesItem", {
    "userId": str,
    "name": str,
    "kind": str,
    "text": str,
    "canvasId": str | None,
})

DrawingRoomViewAlbumsItem = TypedDict("DrawingRoomViewAlbumsItem", {
    "ownerId": str,
    "ownerName": str,
    "prompt": str,
    "entries": list[DrawingRoomViewAlbumsItemEntriesItem],
})

DrawingRoomViewStellarDrop = TypedDict("DrawingRoomViewStellarDrop", {
    "seriesKey": str,
    "name": str,
    "description": str,
    "icon": str,
    "quality": str,
    "acquiredUtc": str,
})

DrawingRoomView = TypedDict("DrawingRoomView", {
    "id": str,
    "name": str,
    "mode": str,
    "hostId": str,
    "phase": str,
    "phaseId": str,
    "revision": str | int,
    "serverUtc": str,
    "deadlineUtc": str | None,
    "drawingSeconds": str | int,
    "rounds": str | int,
    "round": str | int,
    "turn": str | int,
    "totalTurns": str | int,
    "drawerId": str | None,
    "players": list[DrawingRoomViewPlayersItem],
    "choices": list[str],
    "prompt": str | None,
    "wordLength": str | int,
    "canDraw": bool,
    "canGuess": bool,
    "submitted": bool,
    "canvasId": str | None,
    "previousCanvasId": str | None,
    "chat": list[DrawingRoomViewChatItem],
    "albums": list[DrawingRoomViewAlbumsItem],
    "wordPack": str,
    "difficulty": str,
    "wordPackName": str,
    "difficultyName": str,
    "refreshCost": str | int,
    "canRefreshChoices": bool,
    "choicesRefreshed": bool,
    "balance": int | Decimal | str,
    "closedReason": NotRequired[str | None],
    "stellarDrop": NotRequired[DrawingRoomViewStellarDrop | None],
})

DrawingOptionsWordPacksItem = TypedDict("DrawingOptionsWordPacksItem", {
    "code": str,
    "name": str,
    "description": str,
    "wordCount": str | int,
})

DrawingOptionsDifficultiesItem = TypedDict("DrawingOptionsDifficultiesItem", {
    "code": str,
    "name": str,
    "description": str,
})

DrawingOptions = TypedDict("DrawingOptions", {
    "wordPacks": list[DrawingOptionsWordPacksItem],
    "difficulties": list[DrawingOptionsDifficultiesItem],
    "refreshCost": str | int,
})

DrawingCanvasViewStrokesItemPointsItem = TypedDict("DrawingCanvasViewStrokesItemPointsItem", {
    "x": str | float,
    "y": str | float,
})

DrawingCanvasViewStrokesItem = TypedDict("DrawingCanvasViewStrokesItem", {
    "id": str,
    "color": str,
    "width": str | int,
    "points": list[DrawingCanvasViewStrokesItemPointsItem],
})

DrawingCanvasView = TypedDict("DrawingCanvasView", {
    "id": str,
    "revision": str | int,
    "strokes": list[DrawingCanvasViewStrokesItem],
})

DrawingCommand = TypedDict("DrawingCommand", {
    "operationId": str,
    "action": str,
    "phaseId": NotRequired[str | None],
    "text": NotRequired[str | None],
    "ready": NotRequired[bool],
})

DrawingHeartbeat = TypedDict("DrawingHeartbeat", {
    "revision": str | int,
    "canvasId": str | None,
    "canvasRevision": str | int,
    "serverUtc": str,
    "online": list[str],
    "balance": int | Decimal | str | None,
})

DrawingInkRequest = TypedDict("DrawingInkRequest", {
    "operationId": str,
    "phaseId": str,
    "canvasId": str,
    "action": str,
    "strokeId": NotRequired[str | None],
    "color": NotRequired[str | None],
    "width": NotRequired[str | int],
    "points": NotRequired[list[DrawingCanvasViewStrokesItemPointsItem] | None],
})

DrawingCanvasChange = TypedDict("DrawingCanvasChange", {
    "roomId": str,
    "canvasId": str,
    "revision": str | int,
    "operationId": str,
    "action": str,
    "stroke": DrawingCanvasViewStrokesItem | None,
})

LeaderboardPageItem = TypedDict("LeaderboardPageItem", {
    "userId": str,
    "displayName": str,
    "avatarKey": str,
    "score": int | Decimal | str,
    "rank": str | int | None,
    "isSelf": bool,
    "maxTile": NotRequired[str | int | None],
    "elapsedMilliseconds": NotRequired[str | int | None],
})

LeaderboardPage = TypedDict("LeaderboardPage", {
    "board": str,
    "period": str,
    "periodStartUtc": str | None,
    "items": list[LeaderboardPageItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
    "me": LeaderboardPageItem,
    "canRank": bool,
    "updatedUtc": str,
    "monthlyRewards": NotRequired[list[str | int] | None],
})

ChatBubbleWardrobeSkinsItem = TypedDict("ChatBubbleWardrobeSkinsItem", {
    "key": str,
    "name": str,
    "rarity": str,
    "price": NotRequired[str | int | None],
    "owned": NotRequired[bool],
})

ChatBubbleWardrobe = TypedDict("ChatBubbleWardrobe", {
    "equipped": str,
    "skins": list[ChatBubbleWardrobeSkinsItem],
})

EquipChatBubbleSkin = TypedDict("EquipChatBubbleSkin", {
    "key": str,
})

ConversationSummary = TypedDict("ConversationSummary", {
    "id": str,
    "kind": Literal[0, 1],
    "name": str,
    "preview": str,
    "updatedAt": str,
    "unread": str | int,
    "muted": bool,
    "closed": bool,
    "viewerId": NotRequired[str | None],
    "joinedSequence": NotRequired[str | int | None],
    "lastSequence": NotRequired[str | int | None],
    "lastUnreadSequence": NotRequired[str | int | None],
    "lastUnreadMentionSequence": NotRequired[str | int | None],
    "recallRevision": NotRequired[str | int],
    "hiddenSenderIds": NotRequired[list[str]],
    "pinned": NotRequired[bool],
    "avatarKey": NotRequired[str],
    "unreadMentions": NotRequired[str | int],
})

ConversationDetailMembersItem = TypedDict("ConversationDetailMembersItem", {
    "userId": str,
    "name": str,
    "role": Literal[0, 1, 2],
    "lastReadSequence": str | int,
    "avatarKey": NotRequired[str],
    "userName": NotRequired[str],
    "joinedSequence": NotRequired[str | int],
    "settingsVersion": NotRequired[str | int],
    "groupNickname": NotRequired[str | None],
    "hiddenByMe": NotRequired[bool],
    "silencedUntil": NotRequired[str | None],
})

MessageItemQuote = TypedDict("MessageItemQuote", {
    "messageId": str,
    "senderName": str,
    "preview": str,
    "available": bool,
    "senderId": NotRequired[str | None],
})

MessageItemMentionsItem = TypedDict("MessageItemMentionsItem", {
    "start": str | int,
    "length": str | int,
    "userId": str | None,
    "all": bool,
})

MessageItemCard = TypedDict("MessageItemCard", {
    "kind": str,
    "version": str | int,
    "data": object,
})

MessageItemReactionsItem = TypedDict("MessageItemReactionsItem", {
    "emoji": str,
    "count": str | int,
    "mine": bool,
})

MessageItem = TypedDict("MessageItem", {
    "id": str,
    "sequence": str | int,
    "senderId": str | None,
    "senderName": str,
    "body": str,
    "createdAt": str,
    "recalledAt": NotRequired[str | None],
    "avatarKey": NotRequired[str],
    "bubbleSkin": NotRequired[str | None],
    "quote": NotRequired[MessageItemQuote | None],
    "mentions": NotRequired[list[MessageItemMentionsItem]],
    "card": NotRequired[MessageItemCard | None],
    "canForward": NotRequired[bool],
    "reactions": NotRequired[list[MessageItemReactionsItem]],
    "threadReplies": NotRequired[str | int],
})

ConversationDetail = TypedDict("ConversationDetail", {
    "id": str,
    "kind": Literal[0, 1],
    "name": str,
    "closed": bool,
    "adminOnly": bool,
    "myRole": Literal[0, 1, 2],
    "muted": bool,
    "blocked": bool,
    "joinedSequence": str | int,
    "members": list[ConversationDetailMembersItem],
    "messages": list[MessageItem],
    "hasOlder": bool,
    "viewerId": NotRequired[str | None],
    "pinned": NotRequired[bool],
    "hasNewer": NotRequired[bool],
    "unreadMentions": NotRequired[str | int],
    "firstUnreadMentionId": NotRequired[str | None],
})

ConversationFlagBody = TypedDict("ConversationFlagBody", {
    "enabled": bool,
})

SendCardBody = TypedDict("SendCardBody", {
    "kind": str,
    "data": object,
    "replyToMessageId": NotRequired[str | None],
    "note": NotRequired[str | None],
    "expectedJoinedSequence": NotRequired[str | int | None],
    "operationId": str,
})

ForwardTextBody = TypedDict("ForwardTextBody", {
    "sourceConversationId": str,
    "messageId": str,
    "note": NotRequired[str | None],
    "expectedJoinedSequence": NotRequired[str | int | None],
    "operationId": str,
})

DeliverMessageRequest = TypedDict("DeliverMessageRequest", {
    "card": NotRequired[SendCardBody | None],
    "forward": NotRequired[ForwardTextBody | None],
})

ChatReceipt = TypedDict("ChatReceipt", {
    "conversationId": str,
    "operationId": str,
    "messageId": str,
    "sequence": str | int,
})

ForwardBundleBody = TypedDict("ForwardBundleBody", {
    "sourceConversationId": str,
    "messageIds": list[str],
    "note": NotRequired[str | None],
    "expectedJoinedSequence": NotRequired[str | int | None],
    "operationId": str,
})

SendMessageBody = TypedDict("SendMessageBody", {
    "body": str,
    "replyToMessageId": NotRequired[str | None],
    "expectedJoinedSequence": NotRequired[str | int | None],
    "operationId": str,
})

SetReactionBody = TypedDict("SetReactionBody", {
    "emoji": str,
    "enabled": bool,
})

RedPacketClaimItem = TypedDict("RedPacketClaimItem", {
    "name": str,
    "avatarKey": str,
    "amount": int | Decimal | str,
    "mine": bool,
    "bestLuck": bool,
})

ReplyThreadRepliesItem = TypedDict("ReplyThreadRepliesItem", {
    "id": str,
    "sequence": str | int,
    "senderId": str | None,
    "senderName": str,
    "body": str,
    "createdAt": str,
    "recalledAt": NotRequired[str | None],
    "avatarKey": NotRequired[str],
    "bubbleSkin": NotRequired[str | None],
    "quote": NotRequired[MessageItemQuote | None],
    "mentions": NotRequired[list[MessageItemMentionsItem]],
    "card": NotRequired[MessageItemCard | None],
    "canForward": NotRequired[bool],
    "reactions": NotRequired[list[MessageItemReactionsItem]],
    "threadReplies": NotRequired[str | int],
})

ReplyThread = TypedDict("ReplyThread", {
    "root": MessageItem | None,
    "replies": list[ReplyThreadRepliesItem],
    "hasMore": bool,
})

PollVoteBody = TypedDict("PollVoteBody", {
    "option": str | int,
})

ReadConversationBody = TypedDict("ReadConversationBody", {
    "sequence": str | int,
    "includeMentions": NotRequired[bool],
})

MessageRecall = TypedDict("MessageRecall", {
    "revision": str | int,
    "messageId": str,
    "sequence": str | int,
    "recalledAt": str,
    "body": str,
})

ConversationIdentity = TypedDict("ConversationIdentity", {
    "id": str,
    "kind": Literal[0, 1],
    "name": str,
    "viewerId": str,
    "joinedSequence": str | int,
})

ConversationTimeline = TypedDict("ConversationTimeline", {
    "joinedSequence": str | int,
    "messages": list[MessageItem],
    "hasMore": bool,
})

MessagingStartDirectRequest = TypedDict("MessagingStartDirectRequest", {
    "otherId": str,
})

ConversationReference = TypedDict("ConversationReference", {
    "conversationId": str,
})

MessagingCreateGroupRequest = TypedDict("MessagingCreateGroupRequest", {
    "name": str,
    "invited": list[str],
})

GroupActionBody = TypedDict("GroupActionBody", {
    "action": str,
    "value": NotRequired[str],
})

GroupMemberSettingsBody = TypedDict("GroupMemberSettingsBody", {
    "action": str,
    "value": str,
    "joinedSequence": str | int,
    "version": str | int,
})

MessagingInboxConversationsItem = TypedDict("MessagingInboxConversationsItem", {
    "id": str,
    "kind": Literal[0, 1],
    "name": str,
    "preview": str,
    "updatedAt": str,
    "unread": str | int,
    "muted": bool,
    "closed": bool,
    "viewerId": NotRequired[str | None],
    "joinedSequence": NotRequired[str | int | None],
    "lastSequence": NotRequired[str | int | None],
    "lastUnreadSequence": NotRequired[str | int | None],
    "lastUnreadMentionSequence": NotRequired[str | int | None],
    "recallRevision": NotRequired[str | int],
    "hiddenSenderIds": NotRequired[list[str]],
    "pinned": NotRequired[bool],
    "avatarKey": NotRequired[str],
    "unreadMentions": NotRequired[str | int],
})

MessagingInboxLatestNotification = TypedDict("MessagingInboxLatestNotification", {
    "title": str,
    "excerpt": str,
    "createdAt": str,
    "id": NotRequired[str | None],
    "read": NotRequired[bool | None],
})

MessagingInboxNotificationChannelsItemTopicsItem = TypedDict("MessagingInboxNotificationChannelsItemTopicsItem", {
    "id": str,
    "name": str,
    "enabled": bool,
})

MessagingInboxNotificationChannelsItem = TypedDict("MessagingInboxNotificationChannelsItem", {
    "id": str,
    "name": str,
    "unread": str | int,
    "muted": bool,
    "latest": MessagingInboxLatestNotification | None,
    "delivery": NotRequired[str | None],
    "walletThreshold": NotRequired[str | int | None],
    "topics": NotRequired[list[MessagingInboxNotificationChannelsItemTopicsItem]],
})

MessagingInbox = TypedDict("MessagingInbox", {
    "conversations": list[MessagingInboxConversationsItem],
    "unread": str | int,
    "unreadNotifications": str | int,
    "latestNotification": NotRequired[MessagingInboxLatestNotification | None],
    "notificationChannels": NotRequired[list[MessagingInboxNotificationChannelsItem]],
})

ChatMediaAccess = TypedDict("ChatMediaAccess", {
    "url": str,
    "expiresAt": str,
})

ChatFileItem = TypedDict("ChatFileItem", {
    "mediaId": str,
    "fileName": str,
    "bytes": str | int,
})

ChatMediaQuota = TypedDict("ChatMediaQuota", {
    "day": str,
    "usedCount": str | int,
    "usedBytes": str | int,
    "limitCount": str | int,
    "limitBytes": str | int,
    "purchases": str | int,
    "purchaseLimit": str | int,
    "nextPrice": str | int | None,
    "extraCount": str | int,
    "extraBytes": str | int,
    "revision": str | int,
    "maxImageBytes": str | int,
    "filesEnabled": bool,
    "maxFileBytes": str | int,
    "extensions": list[str],
    "fileRetentionDays": str | int,
    "purchaseBlock": str | None,
})

ChatMediaItem = TypedDict("ChatMediaItem", {
    "mediaId": str,
    "width": str | int,
    "height": str | int,
})

ChangeChatSticker = TypedDict("ChangeChatSticker", {
    "enabled": bool,
    "messageId": NotRequired[str | None],
    "uploadOperationId": NotRequired[str | None],
})

ReportMessageBody = TypedDict("ReportMessageBody", {
    "reason": str,
})

NotificationItemBadge = TypedDict("NotificationItemBadge", {
    "seriesName": str,
    "tierName": str,
    "quality": str,
    "icon": str,
})

NotificationItemWallet = TypedDict("NotificationItemWallet", {
    "amount": int | Decimal | str,
    "balanceAfter": int | Decimal | str,
    "description": str,
})

NotificationItem = TypedDict("NotificationItem", {
    "id": str,
    "title": str,
    "body": str,
    "link": str | None,
    "createdAt": str,
    "read": bool,
    "sourceApplication": NotRequired[str | None],
    "badge": NotRequired[NotificationItemBadge | None],
    "markdown": NotRequired[bool],
    "channel": NotRequired[str],
    "wallet": NotRequired[NotificationItemWallet | None],
})

NotificationChannelDeliveryBody = TypedDict("NotificationChannelDeliveryBody", {
    "delivery": str,
})

NotificationChannelThresholdBody = TypedDict("NotificationChannelThresholdBody", {
    "threshold": int,
})

NotificationChannelMuteBody = TypedDict("NotificationChannelMuteBody", {
    "muted": bool,
})

NotificationChannelReadBody = TypedDict("NotificationChannelReadBody", {
    "throughId": str,
})

NotificationTopicBody = TypedDict("NotificationTopicBody", {
    "enabled": bool,
})

SkinShopViewRates = TypedDict("SkinShopViewRates", {
    "drawPrice": str | int,
    "scale": str | int,
    "mythic": str | int,
    "legendary": str | int,
    "seedPercent": str | int,
    "exclusivePercent": str | int,
    "minGiftValue": str | int,
    "maxGiftValue": str | int,
    "mythicDuplicateRefund": str | int,
    "legendaryDuplicateRefund": str | int,
    "giftExchangePercent": NotRequired[str | int | None],
})

SkinShopViewGiftPoolItem = TypedDict("SkinShopViewGiftPoolItem", {
    "kind": str,
    "key": str,
    "name": str,
    "quantity": NotRequired[str | int],
    "exclusive": NotRequired[bool],
    "imagePath": NotRequired[str | None],
    "columns": NotRequired[str | int],
    "rows": NotRequired[str | int],
    "index": NotRequired[str | int],
    "duplicate": NotRequired[bool],
    "unitValue": NotRequired[str | int],
    "value": NotRequired[str | int],
    "maxQuantity": NotRequired[str | int | None],
    "refund": NotRequired[str | int],
    "exchangeValue": NotRequired[str | int | None],
})

SkinShopViewPersonalizationCardSkinsItem = TypedDict("SkinShopViewPersonalizationCardSkinsItem", {
    "key": str,
    "name": str,
    "rarity": str,
    "price": NotRequired[str | int | None],
    "owned": NotRequired[bool],
})

SkinShopViewPersonalizationCard = TypedDict("SkinShopViewPersonalizationCard", {
    "equipped": str,
    "skins": list[SkinShopViewPersonalizationCardSkinsItem],
})

SkinShopViewPersonalizationAvatar = TypedDict("SkinShopViewPersonalizationAvatar", {
    "equipped": str,
    "skins": list[SkinShopViewPersonalizationCardSkinsItem],
})

SkinShopViewPersonalization = TypedDict("SkinShopViewPersonalization", {
    "card": SkinShopViewPersonalizationCard,
    "avatar": SkinShopViewPersonalizationAvatar,
})

SkinShopViewPity = TypedDict("SkinShopViewPity", {
    "legendaryLimit": str | int,
    "mythicLimit": str | int,
    "legendaryRemaining": str | int,
    "mythicRemaining": str | int,
    "legendaryBoostStart": str | int,
    "mythicBoostStart": str | int,
    "legendaryStep": str | int,
    "mythicStep": str | int,
    "nextLegendary": str | int,
    "nextMythic": str | int,
})

SkinShopViewStamps = TypedDict("SkinShopViewStamps", {
    "legendary": str | int,
    "mythic": str | int,
    "cost": str | int,
})

SkinShopViewShards = TypedDict("SkinShopViewShards", {
    "balance": str | int,
    "rareCost": str | int,
    "epicCost": str | int,
    "perDraw": str | int,
})

SkinShopViewPendingDrawExpected = TypedDict("SkinShopViewPendingDrawExpected", {
    "balance": int | Decimal | str,
    "cost": str | int,
    "legendaryRemaining": NotRequired[str | int | None],
    "mythicRemaining": NotRequired[str | int | None],
})

SkinShopViewPendingDraw = TypedDict("SkinShopViewPendingDraw", {
    "operationId": str,
    "kind": str,
    "cost": str | int,
    "balance": int | Decimal | str,
    "prizes": list[SkinShopViewGiftPoolItem],
    "refund": NotRequired[str | int],
    "expected": NotRequired[SkinShopViewPendingDrawExpected | None],
    "pity": NotRequired[SkinShopViewPity | None],
    "stamps": NotRequired[SkinShopViewStamps | None],
    "shards": NotRequired[SkinShopViewShards | None],
    "chooseGifts": NotRequired[bool | None],
})

SkinShopView = TypedDict("SkinShopView", {
    "balance": int | Decimal | str,
    "wardrobe": ChatBubbleWardrobe,
    "rates": SkinShopViewRates,
    "giftPool": list[SkinShopViewGiftPoolItem],
    "bag": list[SkinShopViewGiftPoolItem],
    "personalization": SkinShopViewPersonalization,
    "pity": NotRequired[SkinShopViewPity | None],
    "stamps": NotRequired[SkinShopViewStamps | None],
    "shards": NotRequired[SkinShopViewShards | None],
    "pendingDraw": NotRequired[SkinShopViewPendingDraw | None],
})

SkinShopOrder = TypedDict("SkinShopOrder", {
    "operationId": str,
    "kind": str,
    "count": NotRequired[str | int],
    "skin": NotRequired[str | None],
    "pool": NotRequired[str],
    "chooseGifts": NotRequired[bool | None],
    "expected": NotRequired[SkinShopViewPendingDrawExpected | None],
})

SkinShopReceipt = TypedDict("SkinShopReceipt", {
    "operationId": str,
    "kind": str,
    "cost": str | int,
    "balance": int | Decimal | str,
    "prizes": list[SkinShopViewGiftPoolItem],
    "refund": NotRequired[str | int],
    "expected": NotRequired[SkinShopViewPendingDrawExpected | None],
    "pity": NotRequired[SkinShopViewPity | None],
    "stamps": NotRequired[SkinShopViewStamps | None],
    "shards": NotRequired[SkinShopViewShards | None],
    "chooseGifts": NotRequired[bool | None],
})

SkinGiftOrder = TypedDict("SkinGiftOrder", {
    "operationId": str,
    "drawOperationId": str,
    "exchange": list[str | int],
})

SkinGiftReceipt = TypedDict("SkinGiftReceipt", {
    "operationId": str,
    "drawOperationId": str,
    "exchange": list[str | int],
    "credit": str | int,
    "balance": int | Decimal | str,
})

SkinDrawHistoryItem = TypedDict("SkinDrawHistoryItem", {
    "operationId": str,
    "createdAt": str | None,
    "cost": str | int,
    "prizes": list[SkinShopViewGiftPoolItem],
    "stamps": NotRequired[SkinShopViewStamps | None],
    "shards": NotRequired[SkinShopViewShards | None],
    "chooseGifts": NotRequired[bool | None],
    "gifts": NotRequired[SkinGiftReceipt | None],
})

SkinDrawHistory = TypedDict("SkinDrawHistory", {
    "items": list[SkinDrawHistoryItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
})

SkinRedemption = TypedDict("SkinRedemption", {
    "operationId": str,
    "skin": str,
})

MessagingUnreadCount = TypedDict("MessagingUnreadCount", {
    "unread": str | int,
})

MessageUser = TypedDict("MessageUser", {
    "id": str,
    "name": str,
    "userName": str,
})

UserProfileView = TypedDict("UserProfileView", {
    "userId": str,
    "displayName": str,
    "userName": str,
    "avatarKey": str,
    "bio": str,
    "isSelf": bool,
    "email": str | None,
    "phoneNumber": str | None,
    "officeLocation": str | None,
    "status": NotRequired[str],
    "emailVerified": NotRequired[bool | None],
    "pendingEmail": NotRequired[str | None],
})

ScratchOverviewPendingTicketLayoutPrimaryItem = TypedDict("ScratchOverviewPendingTicketLayoutPrimaryItem", {
    "value": str,
    "caption": NotRequired[str | None],
    "isWinning": NotRequired[bool],
    "amount": NotRequired[str | int | None],
})

ScratchOverviewPendingTicketLayout = TypedDict("ScratchOverviewPendingTicketLayout", {
    "kind": Literal[0, 1, 2, 3, 4, 5],
    "primary": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
    "cells": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
})

ScratchOverviewPendingTicket = TypedDict("ScratchOverviewPendingTicket", {
    "id": str,
    "gameType": Literal[0, 1, 2, 3, 4, 5],
    "gameName": str,
    "ruleText": str,
    "imagePath": str,
    "price": str | int,
    "reward": str | int,
    "balanceAfter": int | Decimal | str,
    "layout": ScratchOverviewPendingTicketLayout,
    "isRevealed": bool,
    "purchasedAt": str,
    "revealedAt": str | None,
})

ScratchGameDefinitionPrizesItem = TypedDict("ScratchGameDefinitionPrizesItem", {
    "reward": str | int,
    "weight": str | int,
    "probability": NotRequired[str | float],
})

ScratchGameDefinition = TypedDict("ScratchGameDefinition", {
    "type": Literal[0, 1, 2, 3, 4, 5],
    "code": str,
    "name": str,
    "price": str | int,
    "imagePath": str,
    "ruleText": str,
    "prizes": list[ScratchGameDefinitionPrizesItem],
    "thumbnailPath": NotRequired[str | None],
    "maximumReward": NotRequired[str | int],
    "expectedReward": NotRequired[str | float],
    "returnRate": NotRequired[str | float],
    "hitRate": NotRequired[str | float],
})

ScratchOverview = TypedDict("ScratchOverview", {
    "balance": int | Decimal | str,
    "pendingTicket": ScratchOverviewPendingTicket | None,
    "purchasableGameTypes": list[Literal[0, 1, 2, 3, 4, 5]],
    "games": list[ScratchGameDefinition],
})

ScratchTicketPageItem = TypedDict("ScratchTicketPageItem", {
    "id": str,
    "gameType": Literal[0, 1, 2, 3, 4, 5],
    "gameName": str,
    "thumbnailPath": str,
    "price": str | int,
    "reward": str | int,
    "balanceAfter": int | Decimal | str,
    "isRevealed": bool,
    "purchasedAt": str,
    "revealedAt": str | None,
})

ScratchTicketPage = TypedDict("ScratchTicketPage", {
    "items": list[ScratchTicketPageItem],
    "totalCount": str | int,
    "page": str | int,
    "pageSize": str | int,
    "totalPages": str | int,
})

ScratchGameplayPurchaseRequest = TypedDict("ScratchGameplayPurchaseRequest", {
    "gameType": Literal[0, 1, 2, 3, 4, 5],
    "operationId": str,
})

ScratchPurchaseResultTicketLayout = TypedDict("ScratchPurchaseResultTicketLayout", {
    "kind": Literal[0, 1, 2, 3, 4, 5],
    "primary": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
    "cells": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
})

ScratchPurchaseResultTicket = TypedDict("ScratchPurchaseResultTicket", {
    "id": str,
    "gameType": Literal[0, 1, 2, 3, 4, 5],
    "gameName": str,
    "ruleText": str,
    "imagePath": str,
    "price": str | int,
    "reward": str | int,
    "balanceAfter": int | Decimal | str,
    "layout": ScratchPurchaseResultTicketLayout,
    "isRevealed": bool,
    "purchasedAt": str,
    "revealedAt": str | None,
})

ScratchPurchaseResult = TypedDict("ScratchPurchaseResult", {
    "succeeded": bool,
    "error": str | None,
    "balance": int | Decimal | str,
    "ticket": ScratchPurchaseResultTicket | None,
    "alreadyProcessed": NotRequired[bool],
})

ScratchTicketItemLayout = TypedDict("ScratchTicketItemLayout", {
    "kind": Literal[0, 1, 2, 3, 4, 5],
    "primary": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
    "cells": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
})

ScratchTicketItem = TypedDict("ScratchTicketItem", {
    "id": str,
    "gameType": Literal[0, 1, 2, 3, 4, 5],
    "gameName": str,
    "ruleText": str,
    "imagePath": str,
    "price": str | int,
    "reward": str | int,
    "balanceAfter": int | Decimal | str,
    "layout": ScratchTicketItemLayout,
    "isRevealed": bool,
    "purchasedAt": str,
    "revealedAt": str | None,
})

ScratchRevealResultTicketLayout = TypedDict("ScratchRevealResultTicketLayout", {
    "kind": Literal[0, 1, 2, 3, 4, 5],
    "primary": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
    "cells": list[ScratchOverviewPendingTicketLayoutPrimaryItem],
})

ScratchRevealResultTicket = TypedDict("ScratchRevealResultTicket", {
    "id": str,
    "gameType": Literal[0, 1, 2, 3, 4, 5],
    "gameName": str,
    "ruleText": str,
    "imagePath": str,
    "price": str | int,
    "reward": str | int,
    "balanceAfter": int | Decimal | str,
    "layout": ScratchRevealResultTicketLayout,
    "isRevealed": bool,
    "purchasedAt": str,
    "revealedAt": str | None,
})

ScratchRevealResult = TypedDict("ScratchRevealResult", {
    "succeeded": bool,
    "error": str | None,
    "balance": int | Decimal | str,
    "ticket": ScratchRevealResultTicket | None,
    "alreadyProcessed": NotRequired[bool],
    "badge": NotRequired[FarmResultBadge | None],
})
