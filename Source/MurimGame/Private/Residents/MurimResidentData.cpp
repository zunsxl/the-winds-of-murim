#include "Residents/MurimResidentData.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "MurimResidentValidator.h"

namespace
{
constexpr int32 MostRows = 256;

bool ReadNumber(const FJsonObject& From, const TCHAR* Field, double& Out)
{
	const TSharedPtr<FJsonValue> Value = From.TryGetField(Field);
	return Value.IsValid() && Value->Type == EJson::Number && Value->TryGetNumber(Out) && FMath::IsFinite(Out);
}

bool ReadWhole(const FJsonObject& From, const TCHAR* Field, int32& Out)
{
	double Value = 0.0;
	if (!ReadNumber(From, Field, Value) || FMath::Abs(Value) > 1.0e6 || Value != FMath::RoundToDouble(Value))
	{
		return false;
	}
	Out = static_cast<int32>(Value);
	return true;
}

bool ReadNumbers(const FJsonObject& From, const TCHAR* Field, TArrayView<double> Out)
{
	const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
	if (!From.TryGetArrayField(Field, Values) || !Values || Values->Num() != Out.Num())
	{
		return false;
	}
	for (int32 Index = 0; Index < Out.Num(); ++Index)
	{
		const TSharedPtr<FJsonValue>& Value = (*Values)[Index];
		if (!Value.IsValid() || Value->Type != EJson::Number || !Value->TryGetNumber(Out[Index]) ||
		    !FMath::IsFinite(Out[Index]))
		{
			return false;
		}
	}
	return true;
}

bool ReadPlace(const FJsonObject& From, const TCHAR* Field, FMurimVec3& Out)
{
	double Values[3] = {};
	const bool bRead = ReadNumbers(From, Field, Values);
	Out = FMurimVec3{Values[0], Values[1], Values[2]};
	return bRead;
}

/** The first part that cannot be read, or nullptr. */
const TCHAR* ReadEyes(const FJsonObject& Row, FMurimResidentEyes& Out)
{
	const TSharedPtr<FJsonObject>* Eyes = nullptr;
	const TSharedPtr<FJsonObject>* Look = nullptr;
	if (!Row.TryGetObjectField(TEXT("eyes"), Eyes) || !ReadPlace(**Eyes, TEXT("leftCm"), Out.LeftCm) ||
	    !ReadPlace(**Eyes, TEXT("rightCm"), Out.RightCm))
	{
		return TEXT("eyes");
	}
	const bool bLook = (*Eyes)->TryGetObjectField(TEXT("lookDeg"), Look) &&
	                   ReadNumber(**Look, TEXT("in"), Out.Look.InDeg) && ReadNumber(**Look, TEXT("out"), Out.Look.OutDeg) &&
	                   ReadNumber(**Look, TEXT("up"), Out.Look.UpDeg) && ReadNumber(**Look, TEXT("down"), Out.Look.DownDeg);
	return bLook ? nullptr : TEXT("lookDeg");
}

/** Reads all it can, so that the validator can say who it was and which field is broken. */
FMurimResidentSpec ReadResident(const FJsonObject& Row)
{
	FMurimResidentSpec Out;
	const auto Need = [&Out](bool bRead, const TCHAR* Field)
	{
		if (!bRead && Out.Unreadable.IsEmpty())
		{
			Out.Unreadable = Field;
		}
	};
	Need(ReadWhole(Row, TEXT("id"), Out.Id), TEXT("id"));
	Need(Row.TryGetStringField(TEXT("key"), Out.Key), TEXT("key"));
	Need(Row.TryGetStringField(TEXT("district"), Out.District), TEXT("district"));
	Need(Row.TryGetStringField(TEXT("place"), Out.Place), TEXT("place"));
	Need(ReadPlace(Row, TEXT("feetCm"), Out.FeetCm), TEXT("feetCm"));
	Need(ReadNumber(Row, TEXT("yawDeg"), Out.YawDeg), TEXT("yawDeg"));
	Need(Row.TryGetBoolField(TEXT("contactShadow"), Out.bContactShadow), TEXT("contactShadow"));
	const TCHAR* const Eyes = ReadEyes(Row, Out.Eyes);
	Need(!Eyes, Eyes);
	return Out;
}

bool ReadAttention(const FJsonObject& Root, FMurimResidentAttentionConfig& Out)
{
	const TSharedPtr<FJsonObject>* From = nullptr;
	double Look[2] = {};
	double Rest[2] = {};
	const bool bRead = Root.TryGetObjectField(TEXT("attention"), From) &&
	                   ReadNumber(**From, TEXT("noticeCm"), Out.NoticeCm) &&
	                   ReadNumber(**From, TEXT("halfViewDeg"), Out.HalfViewDeg) &&
	                   ReadWhole(**From, TEXT("maxLookers"), Out.MaxLookers) &&
	                   ReadNumbers(**From, TEXT("lookSec"), Look) && ReadNumbers(**From, TEXT("restSec"), Rest);
	Out.LookMinSec = Look[0];
	Out.LookMaxSec = Look[1];
	Out.RestMinSec = Rest[0];
	Out.RestMaxSec = Rest[1];
	return bRead;
}

bool ReadConfig(const FJsonObject& Root, FMurimResidentsConfig& Out, FString& OutFault)
{
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (!ReadWhole(Root, TEXT("schemaVersion"), Out.SchemaVersion))
	{
		OutFault = TEXT("invalid or missing schemaVersion");
		return false;
	}
	if (!Root.TryGetArrayField(TEXT("residents"), Rows) || !Rows || Rows->Num() > MostRows)
	{
		OutFault = TEXT("invalid or missing residents");
		return false;
	}
	if (!ReadAttention(Root, Out.Attention))
	{
		Out.Attention.NoticeCm = -1.0; // The validator refuses it and says so
	}
	for (const TSharedPtr<FJsonValue>& Row : *Rows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		Out.Residents.Add(Row.IsValid() && Row->TryGetObject(Object) ? ReadResident(**Object) : FMurimResidentSpec{});
	}
	return true;
}

FString AssetPath(const FMurimResidentSpec& Resident, const TCHAR* Prefix, const TCHAR* Suffix)
{
	const FString Name = FString::Printf(TEXT("%s_SJ2_%02d_%s%s"), Prefix, Resident.Id, *Resident.Key, Suffix);
	return FString::Printf(TEXT("/Game/Characters/Residents/%s/%s.%s"), *Resident.Key, *Name, *Name);
}
} // namespace

bool FMurimResidentData::Load(FMurimResidentsConfig& OutConfig, const FString& OverrideFullPath)
{
	const TCHAR* const File = MurimDataFiles::Residents;
	OutConfig = FMurimResidentsConfig{};
	const FString Path =
	    OverrideFullPath.IsEmpty() ? UMurimConfigFileLoader::ResolveDataFilePath(File) : OverrideFullPath;
	TSharedPtr<FJsonObject> Root;
	FString Fault;
	FMurimResidentsConfig Parsed;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Path, File, Root, Fault) || !ReadConfig(*Root, Parsed, Fault))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s' failed validation (%s); no residents stand in the city."), File,
		       *Fault);
		return false;
	}
	const FMurimConfigValidationResult Checked = MurimResidentValidator::ValidateResidents(Parsed);
	if (!Checked.Warnings.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s': %d of 24 residents can stand. %s"), File,
		       Parsed.Residents.Num(), *FString::Join(Checked.Warnings, TEXT("; ")));
	}
	OutConfig = Parsed;
	return Checked.bValid;
}

FString FMurimResidentData::MeshPath(const FMurimResidentSpec& Resident)
{
	return AssetPath(Resident, TEXT("SK"), TEXT(""));
}

FString FMurimResidentData::StancePath(const FMurimResidentSpec& Resident)
{
	return AssetPath(Resident, TEXT("A"), TEXT("_Idle"));
}

FString FMurimResidentData::WalkPath(const FMurimResidentSpec& Resident)
{
	return AssetPath(Resident, TEXT("A"), TEXT("_Walk"));
}
