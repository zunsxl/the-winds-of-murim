#include "MurimResidentValidator.h"
#include "MurimCoreMath.h"

namespace
{
const TCHAR* const CastKeys[FMurimResidentsConfig::CastSize] = {
    TEXT("Porter"),     TEXT("Pilot"),        TEXT("Shipwright"), TEXT("Runner"),       TEXT("TeaFactor"),
    TEXT("FishSeller"), TEXT("Dyer"),         TEXT("Cook"),       TEXT("Inspector"),    TEXT("Scribe"),
    TEXT("Constable"),  TEXT("Broker"),       TEXT("TeaHost"),    TEXT("LanternMaker"), TEXT("Instructor"),
    TEXT("Escort"),     TEXT("Orchard"),      TEXT("Weaver"),     TEXT("Mender"),       TEXT("WaterCarrier"),
    TEXT("Florist"),    TEXT("Attendant"),    TEXT("SignalKeeper"), TEXT("Watchman"),
};

constexpr int32 MostPlaceChars = 200;
constexpr double CityHalfWidthCm = 26400.0;
constexpr double CityHalfDepthCm = 28800.0;
constexpr double LowestFeetCm = -500.0;
constexpr double HighestFeetCm = 6000.0;

bool IsWithin(double Value, double Least, double Most)
{
	return MurimCoreMath::IsFiniteDouble(Value) && Value >= Least && Value <= Most;
}

bool AreEyesValid(const FMurimResidentEyes& Eyes)
{
	for (const FMurimVec3& Eye : {Eyes.LeftCm, Eyes.RightCm})
	{
		if (!IsWithin(Eye.X, -60.0, 60.0) || !IsWithin(Eye.Y, -60.0, 60.0) || !IsWithin(Eye.Z, 60.0, 220.0))
		{
			return false;
		}
	}
	// The mesh faces +Y, so the person's left eye has the larger X. A swapped pair would squint outwards.
	return IsWithin(Eyes.LeftCm.X - Eyes.RightCm.X, 3.0, 10.0);
}

bool AreLimitsValid(const FMurimResidentLookLimits& Look)
{
	return IsWithin(Look.InDeg, 5.0, 60.0) && IsWithin(Look.OutDeg, 5.0, 60.0) && IsWithin(Look.UpDeg, 5.0, 60.0) &&
	       IsWithin(Look.DownDeg, 5.0, 60.0);
}

bool IsAttentionValid(const FMurimResidentAttentionConfig& A)
{
	const bool bReach = IsWithin(A.NoticeCm, 100.0, 3000.0) && IsWithin(A.HalfViewDeg, 5.0, 180.0);
	const bool bLook = IsWithin(A.LookMinSec, 0.5, 60.0) && IsWithin(A.LookMaxSec, A.LookMinSec, 60.0);
	const bool bRest = IsWithin(A.RestMinSec, 0.5, 600.0) && IsWithin(A.RestMaxSec, A.RestMinSec, 600.0);
	return bReach && bLook && bRest && A.MaxLookers >= 0 && A.MaxLookers <= 3;
}
} // namespace

const TCHAR* FMurimResidentsConfig::KeyOf(int32 Id)
{
	return Id >= 1 && Id <= CastSize ? CastKeys[Id - 1] : TEXT("");
}

FString FMurimResidentsConfig::NameOf(int32 Id)
{
	return FString::Printf(TEXT("%02d %s"), Id, KeyOf(Id));
}

bool MurimResidentValidator::IsValidResident(const FMurimResidentSpec& Resident, FString& OutFault)
{
	if (!Resident.Unreadable.IsEmpty())
	{
		OutFault = Resident.Unreadable;
		return false;
	}
	const FMurimVec3& Feet = Resident.FeetCm;
	const bool bDistrict = Resident.District.Len() == 2 && Resident.District[0] == TEXT('D') &&
	                       Resident.District[1] >= TEXT('1') && Resident.District[1] <= TEXT('6');
	const bool bFeet = IsWithin(Feet.X, -CityHalfWidthCm, CityHalfWidthCm) &&
	                   IsWithin(Feet.Y, -CityHalfDepthCm, CityHalfDepthCm) &&
	                   IsWithin(Feet.Z, LowestFeetCm, HighestFeetCm);
	const bool bKey = Resident.Id >= 1 && Resident.Id <= FMurimResidentsConfig::CastSize &&
	                  Resident.Key.Equals(FMurimResidentsConfig::KeyOf(Resident.Id), ESearchCase::CaseSensitive);
	const struct
	{
		bool bGood;
		const TCHAR* Field;
	} Checks[] = {
	    {bKey, TEXT("id and key do not belong together")},
	    {bDistrict, TEXT("district")},
	    {!Resident.Place.IsEmpty() && Resident.Place.Len() <= MostPlaceChars, TEXT("place")},
	    {bFeet, TEXT("feetCm")},
	    {IsWithin(Resident.YawDeg, -360.0, 360.0), TEXT("yawDeg")},
	    {AreEyesValid(Resident.Eyes), TEXT("eyes")},
	    {AreLimitsValid(Resident.Eyes.Look), TEXT("lookDeg")},
	};
	for (const auto& Check : Checks)
	{
		if (!Check.bGood)
		{
			OutFault = Check.Field;
			return false;
		}
	}
	return true;
}

FMurimConfigValidationResult MurimResidentValidator::ValidateResidents(FMurimResidentsConfig& InOutConfig)
{
	FMurimConfigValidationResult Result;
	constexpr int32 CastSize = FMurimResidentsConfig::CastSize;
	if (InOutConfig.SchemaVersion != 1 || InOutConfig.Residents.Num() > CastSize)
	{
		Result.bValid = false;
		Result.Warnings.Add(InOutConfig.SchemaVersion != 1 ? TEXT("schemaVersion") : TEXT("more than 24 residents"));
		InOutConfig = FMurimResidentsConfig{};
		return Result;
	}
	if (!IsAttentionValid(InOutConfig.Attention))
	{
		Result.Warnings.Add(TEXT("attention is out of range, using defaults"));
		InOutConfig.Attention = FMurimResidentAttentionConfig{};
	}
	TArray<FMurimResidentSpec> ById;
	bool Stands[CastSize] = {};
	bool Named[CastSize] = {};
	ById.SetNum(CastSize);
	for (int32 Row = 0; Row < InOutConfig.Residents.Num(); ++Row)
	{
		const FMurimResidentSpec& Resident = InOutConfig.Residents[Row];
		FString Fault;
		const bool bGood = IsValidResident(Resident, Fault);
		if (Resident.Id < 1 || Resident.Id > CastSize)
		{
			Result.Warnings.Add(FString::Printf(TEXT("row %d: id"), Row + 1));
			continue;
		}
		const int32 Slot = Resident.Id - 1;
		if (bGood && !Stands[Slot])
		{
			ById[Slot] = Resident;
			Stands[Slot] = true;
			continue;
		}
		Named[Slot] = true;
		Result.Warnings.Add(FMurimResidentsConfig::NameOf(Resident.Id) + TEXT(": ") + (bGood ? TEXT("listed twice") : *Fault));
	}
	InOutConfig.Residents.Reset();
	for (int32 Slot = 0; Slot < CastSize; ++Slot)
	{
		if (Stands[Slot])
		{
			InOutConfig.Residents.Add(ById[Slot]);
		}
		else if (!Named[Slot])
		{
			Result.Warnings.Add(FMurimResidentsConfig::NameOf(Slot + 1) + TEXT(": not in the file"));
		}
	}
	Result.bValid = !InOutConfig.Residents.IsEmpty();
	return Result;
}
