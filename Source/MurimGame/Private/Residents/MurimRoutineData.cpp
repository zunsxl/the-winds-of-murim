#include "Residents/MurimRoutineData.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Misc/Paths.h"
#include "MurimResidentRoutineValidator.h"
#include "Residents/MurimResidentJson.h"

namespace
{
constexpr int32 Districts = 6;
const TCHAR* const DayFields[MurimDayParts] = {TEXT("dawn"), TEXT("morning"), TEXT("midday"), TEXT("afternoon"),
                                               TEXT("dusk"), TEXT("evening"), TEXT("night")};

/** A row with the entries of its day as they are written. */
struct FRoutineRow
{
	FMurimResidentRoutine Routine;
	FString Household;
	FString Bed;
	FString Post; // The room, or the workplace outdoors
};

/** Reads all it can, so that the validator can say who it was and which field is broken. */
FRoutineRow ReadRoutineRow(const FJsonObject& From)
{
	FRoutineRow Out;
	FMurimResidentRoutine& Routine = Out.Routine;
	const auto Need = [&Routine](bool bRead, const TCHAR* Field)
	{
		if (!bRead && Routine.Unreadable.IsEmpty())
		{
			Routine.Unreadable = Field;
		}
	};
	FString Workplace;
	Need(MurimResidentJson::ReadWhole(From, TEXT("id"), Routine.ResidentId), TEXT("id"));
	Need(From.TryGetStringField(TEXT("name"), Routine.Name), TEXT("name"));
	Need(From.TryGetStringField(TEXT("household"), Out.Household), TEXT("household"));
	Need(From.TryGetStringField(TEXT("bed"), Out.Bed), TEXT("bed"));
	Need(From.TryGetStringField(TEXT("workplace"), Workplace), TEXT("workplace"));
	Need(From.TryGetStringField(TEXT("room"), Out.Post), TEXT("room"));
	Out.Post = Out.Post.IsEmpty() ? Workplace : Out.Post;

	const TSharedPtr<FJsonObject>* Day = nullptr;
	const bool bDay = From.TryGetObjectField(TEXT("day"), Day);
	Need(bDay, TEXT("day"));
	for (int32 Part = 0; bDay && Part < MurimDayParts; ++Part)
	{
		Need((*Day)->TryGetStringArrayField(DayFields[Part], Routine.Places[Part]), DayFields[Part]);
	}
	return Out;
}

bool ReadDistrict(const FString& Path, const FString& File, TArray<FRoutineRow>& InOutRows, FString& OutFault)
{
	TSharedPtr<FJsonObject> Root;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Path, File, Root, OutFault))
	{
		return false;
	}
	int32 Schema = 0;
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (!MurimResidentJson::ReadWhole(*Root, TEXT("schemaVersion"), Schema) || Schema != 1)
	{
		OutFault = TEXT("invalid or missing schemaVersion");
		return false;
	}
	if (!Root->TryGetArrayField(TEXT("rows"), Rows) || !Rows || Rows->Num() > MurimResidentJson::MostRows)
	{
		OutFault = TEXT("invalid or missing rows");
		return false;
	}
	for (const TSharedPtr<FJsonValue>& Row : *Rows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		InOutRows.Add(Row.IsValid() && Row->TryGetObject(Object) ? ReadRoutineRow(**Object) : FRoutineRow{});
	}
	return true;
}

/** Turns the entries into place ids. Homes knows every household as "@" and the number of somebody who lives there. */
void ResolvePlaces(FRoutineRow& Row, const TMap<FString, FString>& Homes)
{
	for (TArray<FString>& Places : Row.Routine.Places)
	{
		for (FString& Place : Places)
		{
			if (Place.StartsWith(TEXT("@")))
			{
				const FString* const Home = Homes.Find(Place);
				if (!Home && Row.Routine.Unreadable.IsEmpty())
				{
					Row.Routine.Unreadable = Place + TEXT(" is nobody");
				}
				Place = Home ? *Home : FString();
			}
			else if (Place == TEXT("Bed"))
			{
				Place = Row.Bed;
			}
			else if (Place == TEXT("Home"))
			{
				Place = Row.Household;
			}
			else if (Place == TEXT("Work"))
			{
				Place = Row.Post;
			}
		}
	}
}
} // namespace

bool FMurimRoutineData::Load(TArray<FMurimResidentRoutine>& OutRoutines, const FMurimClockConfig& Clock,
                             const FString& OverrideFolder)
{
	OutRoutines.Reset();
	const FString Folder = OverrideFolder.IsEmpty()
	                           ? UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::PopulationFolder)
	                           : OverrideFolder;
	TArray<FRoutineRow> Rows;
	for (int32 District = 1; District <= Districts; ++District)
	{
		const FString File = FString::Printf(TEXT("Residents_D%d.json"), District);
		FString Fault;
		if (!ReadDistrict(Folder / File, File, Rows, Fault))
		{
			UE_LOG(LogMurimGame, Warning, TEXT("Config '%s' failed validation (%s); no resident has a day."), *File,
			       *Fault);
			return false;
		}
	}
	TMap<FString, FString> Homes;
	for (const FRoutineRow& Row : Rows)
	{
		Homes.Add(FString::Printf(TEXT("@%d"), Row.Routine.ResidentId), Row.Household);
	}
	for (FRoutineRow& Row : Rows)
	{
		ResolvePlaces(Row, Homes);
		OutRoutines.Add(MoveTemp(Row.Routine));
	}
	const FMurimConfigValidationResult Checked = MurimResidentRoutineValidator::ValidateRoutines(OutRoutines, Clock);
	if (!Checked.Warnings.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s': %d of %d residents have a day. %s"),
		       MurimDataFiles::PopulationFolder, OutRoutines.Num(), Rows.Num(),
		       *FString::Join(Checked.Warnings, TEXT("; ")));
	}
	return Checked.bValid;
}
