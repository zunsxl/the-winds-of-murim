#include "MurimCrossingsValidator.h"
#include "Containers/Map.h"
#include "Containers/Set.h"
#include "Math/UnrealMathUtility.h"
#include "MurimCoreMath.h"

namespace
{
using FCensus = FMurimCrossingsCensus;

constexpr int32 SumOf(const int32* Values, int32 Count)
{
	return Count == 0 ? 0 : Values[Count - 1] + SumOf(Values, Count - 1);
}
static_assert(SumOf(FCensus::LotsByDistrict, FCensus::DistrictCount) == FCensus::Lots);
static_assert(SumOf(FCensus::LotsByStoreys, 3) == FCensus::Lots);
static_assert(FCensus::LotsByStoreys[0] + 2 * FCensus::LotsByStoreys[1] + 3 * FCensus::LotsByStoreys[2] ==
              FCensus::Storeys);

constexpr double EyeAboveFloorCm = 160.0;

void Fail(FMurimConfigValidationResult& Out, const FString& Message)
{
	Out.bValid = false;
	Out.Warnings.Add(Message);
}

void CheckCount(FMurimConfigValidationResult& Out, const TCHAR* Label, int32 Actual, int32 Expected)
{
	if (Actual != Expected)
	{
		Fail(Out, FString::Printf(TEXT("%s is %d, the drawing has %d"), Label, Actual, Expected));
	}
}

/** A lot that fails here has no valid slot in the district and storey tallies, so the caller must not count it. */
bool IsImpossibleLot(const FMurimCrossingsLot& Lot)
{
	const int32 District = static_cast<int32>(Lot.District);
	return District < 0 || District >= FCensus::DistrictCount || Lot.Storeys < 1 || Lot.Storeys > 3 ||
	       Lot.HalfWidthCm <= 0.0 || Lot.HalfDepthCm <= 0.0 || Lot.FloorZCm <= 0.0;
}

/** Distance from a point to the lot rectangle. Negative inside. */
double DistanceToFootprint(const FMurimCrossingsLot& Lot, double XCm, double YCm)
{
	const double AxisX = MurimCoreMath::LutCosDeg(Lot.YawDeg);
	const double AxisY = MurimCoreMath::LutSinDeg(Lot.YawDeg);
	const double Dx = XCm - Lot.CenterXCm;
	const double Dy = YCm - Lot.CenterYCm;
	const double LocalX = Dx * AxisX + Dy * AxisY;
	const double LocalY = -Dx * AxisY + Dy * AxisX;
	return FMath::Max(FMath::Abs(LocalX) - Lot.HalfWidthCm, FMath::Abs(LocalY) - Lot.HalfDepthCm);
}
/** Neighbouring leaves on one threshold, such as a pair of sliding panels, open one passage together. */
double PassageWidthCm(const FMurimCrossingsDoor& Door, const TArray<FMurimCrossingsDoor>& Doors)
{
	constexpr double TouchCm = 12.0;
	double Width = Door.ClearOpeningCm;
	for (const FMurimCrossingsDoor& Other : Doors)
	{
		const double Gap = FMath::Sqrt(FMath::Square(Other.XCm - Door.XCm) + FMath::Square(Other.YCm - Door.YCm)) -
		                   0.5 * (Other.ClearOpeningCm + Door.ClearOpeningCm);
		if (Other.LotId == Door.LotId && Other.Id != Door.Id && Other.ZCm == Door.ZCm && Gap <= TouchCm)
		{
			Width += Other.ClearOpeningCm;
		}
	}
	return Width;
}
} // namespace

FMurimConfigValidationResult MurimCrossingsValidator::ValidateLots(const TArray<FMurimCrossingsLot>& Lots)
{
	FMurimConfigValidationResult Result;
	int32 ByDistrict[FCensus::DistrictCount] = {};
	int32 ByStoreys[3] = {};
	int32 Landmarks = 0;
	int32 Storeys = 0;
	TSet<FString> Ids;
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		Ids.Add(Lot.Id);
		Landmarks += Lot.bLandmark ? 1 : 0;
		Storeys += Lot.Storeys;
		if (IsImpossibleLot(Lot))
		{
			Fail(Result, FString::Printf(TEXT("Lot %s has an impossible size, floor or district"), *Lot.Id));
			continue;
		}
		const int32 District = static_cast<int32>(Lot.District);
		++ByDistrict[District];
		++ByStoreys[Lot.Storeys - 1];
		if (!Lot.Id.StartsWith(FString::Printf(TEXT("D%d-"), District + 1)))
		{
			Fail(Result, FString::Printf(TEXT("Lot %s is filed under district %d"), *Lot.Id, District + 1));
		}
		for (const FMurimCrossingsLot& Other : Lots)
		{
			if (&Other != &Lot && DistanceToFootprint(Lot, Other.CenterXCm, Other.CenterYCm) < 0.0)
			{
				Fail(Result, FString::Printf(TEXT("Lot %s covers the centre of %s"), *Lot.Id, *Other.Id));
			}
		}
	}
	CheckCount(Result, TEXT("Lot count"), Lots.Num(), FCensus::Lots);
	CheckCount(Result, TEXT("Unique lot IDs"), Ids.Num(), FCensus::Lots);
	CheckCount(Result, TEXT("Landmark lots"), Landmarks, FCensus::LandmarkLots);
	CheckCount(Result, TEXT("Storeys"), Storeys, FCensus::Storeys);
	for (int32 Idx = 0; Idx < FCensus::DistrictCount; ++Idx)
	{
		CheckCount(Result, *FString::Printf(TEXT("D%d lots"), Idx + 1), ByDistrict[Idx], FCensus::LotsByDistrict[Idx]);
	}
	for (int32 Idx = 0; Idx < 3; ++Idx)
	{
		CheckCount(Result, *FString::Printf(TEXT("%d-storey lots"), Idx + 1), ByStoreys[Idx],
		           FCensus::LotsByStoreys[Idx]);
	}
	return Result;
}

FMurimConfigValidationResult MurimCrossingsValidator::ValidateCover(const TArray<FMurimCrossingsLot>& Lots,
                                                                    const TArray<FMurimCoverBox>& Cover)
{
	FMurimConfigValidationResult Result;
	FMurimShelterGrid Grid;
	FString GridError;
	if (!Grid.Build(Cover, GridError))
	{
		Fail(Result, FString::Printf(TEXT("Shelter grid rejected the cover boxes: %s"), *GridError));
		return Result;
	}
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		if (!Grid.IsPointSheltered(Lot.CenterXCm, Lot.CenterYCm, Lot.FloorZCm + EyeAboveFloorCm))
		{
			Fail(Result, FString::Printf(TEXT("Lot %s has no roof over its ground floor"), *Lot.Id));
		}
	}
	return Result;
}

FMurimConfigValidationResult MurimCrossingsValidator::ValidateDoors(const TArray<FMurimCrossingsLot>& Lots,
                                                                    const TArray<FMurimCrossingsDoor>& Doors,
                                                                    TArray<FString>& OutLotsWithoutEntrance)
{
	FMurimConfigValidationResult Result;
	OutLotsWithoutEntrance.Reset();
	TMap<FString, const FMurimCrossingsLot*> ById;
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		ById.Add(Lot.Id, &Lot);
	}
	TSet<FString> Ids;
	TSet<FString> Entered;
	for (const FMurimCrossingsDoor& Door : Doors)
	{
		bool bRepeated = false;
		Ids.Add(Door.Id, &bRepeated);
		if (bRepeated || Door.Id.IsEmpty())
		{
			Fail(Result, FString::Printf(TEXT("Door ID %s is empty or repeated"), *Door.Id));
		}
		const FMurimCrossingsLot* const* Found = ById.Find(Door.LotId);
		if (!Found)
		{
			Fail(Result, FString::Printf(TEXT("Door %s names unknown lot %s"), *Door.Id, *Door.LotId));
			continue;
		}
		const FMurimCrossingsLot& Lot = **Found;
		if (DistanceToFootprint(Lot, Door.XCm, Door.YCm) > FCensus::MaxEntranceOffsetCm)
		{
			Fail(Result, FString::Printf(TEXT("Door %s stands away from lot %s"), *Door.Id, *Lot.Id));
		}
		if (PassageWidthCm(Door, Doors) >= FCensus::MinEntranceCm)
		{
			Entered.Add(Lot.Id);
		}
	}
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		if (!Lot.bOpenAir && !Entered.Contains(Lot.Id))
		{
			OutLotsWithoutEntrance.Add(Lot.Id);
		}
	}
	return Result;
}
