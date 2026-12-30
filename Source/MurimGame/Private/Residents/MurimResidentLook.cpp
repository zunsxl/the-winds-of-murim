#include "Residents/MurimResidentLook.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "MurimResidentTypes.h"
#include "Residents/MurimResidentJson.h"

namespace
{
bool HasOptionalLoad(int32 Model)
{
	// Whole assemblies only, matched to the Tile selectors in resident_loads.py.
	static constexpr int32 Models[] = {2, 3, 4, 5, 7, 9, 10, 12, 13, 14, 17, 18, 19, 21, 22};
	return TConstArrayView<int32>(Models).Contains(Model);
}

bool ReadDye(const FJsonObject& Row, const TCHAR* Field, FColor& Out)
{
	FString Hex;
	if (!MurimResidentJson::ReadString(Row, Field, Hex) || Hex.Len() != 6)
	{
		return false;
	}
	for (const TCHAR Digit : Hex)
	{
		if (!(Digit >= '0' && Digit <= '9') && !(Digit >= 'a' && Digit <= 'f'))
		{
			return false;
		}
	}
	Out = FColor::FromHex(Hex);
	return true;
}

bool ReadLook(const FJsonObject& Row, int32 ExpectedId, FMurimResidentLook& Out)
{
	using MurimResidentJson::ReadWhole;
	return ReadWhole(Row, TEXT("id"), Out.Id) && Out.Id == ExpectedId && ReadWhole(Row, TEXT("model"), Out.Model) &&
	       ReadDye(Row, TEXT("main"), Out.Main) && ReadDye(Row, TEXT("layer"), Out.Layer) &&
	       ReadDye(Row, TEXT("trim"), Out.Trim) && ReadWhole(Row, TEXT("hair"), Out.Hair) &&
	       ReadWhole(Row, TEXT("weather"), Out.Weather) && ReadWhole(Row, TEXT("wear"), Out.Wear) &&
	       ReadWhole(Row, TEXT("carry"), Out.Carry) && ReadWhole(Row, TEXT("height"), Out.Height) && Out.IsValid();
}

bool ReadLooks(const FJsonObject& Root, TArray<FMurimResidentLook>& Out, FString& Fault)
{
	int32 Schema = 0;
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (!MurimResidentJson::ReadWhole(Root, TEXT("schemaVersion"), Schema) || Schema != 1 ||
	    !Root.TryGetArrayField(TEXT("rows"), Rows) || !Rows || Rows->Num() != FMurimResidentLooks::Count)
	{
		Fault = TEXT("expected schemaVersion 1 and 310 rows");
		return false;
	}
	Out.Reserve(Rows->Num());
	TSet<FUintVector4> Palettes;
	for (const TSharedPtr<FJsonValue>& Row : *Rows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		FMurimResidentLook Look;
		if (!Row || !Row->TryGetObject(Object) || !Object || !Object->IsValid() ||
		    !ReadLook(**Object, Out.Num() + 1, Look))
		{
			Fault = FString::Printf(TEXT("invalid look at row %d"), Out.Num() + 1);
			return false;
		}
		// The standing models use their original maps. Only variants have actual dye targets.
		if (Look.Id > FMurimResidentsConfig::CastSize)
		{
			const FUintVector4 Palette(Look.Model, Look.Main.ToPackedRGBA(), Look.Layer.ToPackedRGBA(),
			                           Look.Trim.ToPackedRGBA());
			bool bRepeated = false;
			Palettes.Add(Palette, &bRepeated);
			if (bRepeated)
			{
				Fault = FString::Printf(TEXT("repeated dyes for model %d at row %d"), Look.Model, Look.Id);
				return false;
			}
		}
		Out.Add(Look);
	}
	return true;
}
} // namespace

bool FMurimResidentLook::IsValid() const
{
	if (!FMath::IsWithinInclusive(Id, 1, FMurimResidentLooks::Count) ||
	    !FMath::IsWithinInclusive(Model, 1, FMurimResidentsConfig::CastSize))
	{
		return false;
	}
	if (Id <= FMurimResidentsConfig::CastSize)
	{
		return *this == FMurimResidentLook{Model, Model};
	}
	return FMath::IsWithinInclusive(Hair, 1, 3) && FMath::IsWithinInclusive(Weather, -2, 2) &&
	       FMath::IsWithinInclusive(Wear, 0, 3) && FMath::IsWithinInclusive(Height, 97, 103) &&
	       (Carry == 0 || (Carry == 1 && HasOptionalLoad(Model)));
}

bool FMurimResidentLooks::Load(const FString& OverrideFullPath)
{
	const TCHAR* const File = TEXT("Population/Looks.json");
	const FString Path =
	    OverrideFullPath.IsEmpty() ? UMurimConfigFileLoader::ResolveDataFilePath(File) : OverrideFullPath;
	Rows.Reset();
	TSharedPtr<FJsonObject> Root;
	FString Fault;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Path, File, Root, Fault) || !ReadLooks(*Root, Rows, Fault))
	{
		Rows.Reset();
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s' failed validation (%s). Only original looks are available."),
		       File, *Fault);
		return false;
	}
	return true;
}
