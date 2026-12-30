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
	Need(MurimResidentJson::ReadString(From, TEXT("name"), Routine.Name), TEXT("name"));
	Need(MurimResidentJson::ReadString(From, TEXT("household"), Out.Household), TEXT("household"));
	Need(MurimResidentJson::ReadString(From, TEXT("bed"), Out.Bed), TEXT("bed"));
	Need(MurimResidentJson::ReadString(From, TEXT("workplace"), Workplace), TEXT("workplace"));
	Need(MurimResidentJson::ReadString(From, TEXT("room"), Out.Post), TEXT("room"));
	Out.Post = Out.Post.IsEmpty() ? Workplace : Out.Post;

	const TSharedPtr<FJsonObject>* Day = nullptr;
	const bool bDay = From.TryGetObjectField(TEXT("day"), Day);
	Need(bDay, TEXT("day"));
	for (int32 Part = 0; bDay && Part < MurimDayParts; ++Part)
	{
		Need(MurimResidentJson::ReadStrings(**Day, DayFields[Part], Routine.Places[Part]), DayFields[Part]);
	}
	return Out;
}

/** Adds the rows of one file, or says in one warning why the file as a whole is no good. */
bool ReadRows(const FString& Folder, const FString& File, TArray<TSharedPtr<FJsonValue>>& InOutRows)
{
	TSharedPtr<FJsonObject> Root;
	FString Fault;
	int32 Schema = 0;
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Folder / File, File, Root, Fault))
	{
		if (!MurimResidentJson::ReadWhole(*Root, TEXT("schemaVersion"), Schema) || Schema != 1)
		{
			Fault = TEXT("invalid or missing schemaVersion");
		}
		else if (!Root->TryGetArrayField(TEXT("rows"), Rows) || !Rows || Rows->Num() > MurimResidentJson::MostRows)
		{
			Fault = TEXT("invalid or missing rows");
		}
	}
	if (!Fault.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s' failed validation (%s); no resident has a day."), *File,
		       *Fault);
		return false;
	}
	InOutRows.Append(*Rows);
	return true;
}

/** Where the entries that are not a person's own lead to. */
struct FKnownPlaces
{
	TMap<FString, FString> Homes; // Every household by "@" and the number of somebody who lives there
	TSet<FString> Haunts;
};

/** The place id of an entry, empty if it leads nowhere. */
FString ResolvePlace(const FString& Entry, const FRoutineRow& Row, const FKnownPlaces& Known)
{
	if (Entry == TEXT("Bed"))
	{
		return Row.Bed;
	}
	if (Entry == TEXT("Home"))
	{
		return Row.Household;
	}
	if (Entry == TEXT("Work"))
	{
		return Row.Post;
	}
	if (Entry.StartsWith(TEXT("@")))
	{
		return Known.Homes.FindRef(Entry);
	}
	const FString* const Haunt = Known.Haunts.Find(Entry);
	return Haunt ? *Haunt : FString();
}

/** Turns the entries into place ids. An alternative that leads nowhere is dropped, a habit costs the person the day. */
void ResolvePlaces(FRoutineRow& Row, const FKnownPlaces& Known, TArray<FString>& OutWarnings)
{
	FMurimResidentRoutine& Routine = Row.Routine;
	for (int32 Part = 0; Part < MurimDayParts && Routine.Unreadable.IsEmpty(); ++Part)
	{
		TArray<FString> Places;
		for (const FString& Entry : Routine.Places[Part])
		{
			const FString Place = ResolvePlace(Entry, Row, Known);
			if (!Place.IsEmpty())
			{
				Places.Add(Place);
				continue;
			}
			const FString Fault = FString::Printf(TEXT("%s, %s is %s"), DayFields[Part], *Entry,
			                                      Entry.StartsWith(TEXT("@")) ? TEXT("nobody") : TEXT("no place"));
			if (Places.IsEmpty())
			{
				Routine.Unreadable = Fault;
				break;
			}
			OutWarnings.Add(
			    FString::Printf(TEXT("%02d %s: %s and is dropped"), Routine.ResidentId, *Routine.Name, *Fault));
		}
		Routine.Places[Part] = MoveTemp(Places);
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
	TArray<TSharedPtr<FJsonValue>> ResidentRows;
	TArray<TSharedPtr<FJsonValue>> HauntRows;
	for (int32 District = 1; District <= Districts; ++District)
	{
		if (!ReadRows(Folder, FString::Printf(TEXT("Residents_D%d.json"), District), ResidentRows))
		{
			return false;
		}
	}
	if (!ReadRows(Folder, TEXT("Haunts.json"), HauntRows))
	{
		return false;
	}

	FKnownPlaces Known;
	for (const TSharedPtr<FJsonValue>& Value : HauntRows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		FString Id;
		if (Value.IsValid() && Value->TryGetObject(Object) && MurimResidentJson::ReadString(**Object, TEXT("id"), Id))
		{
			Known.Haunts.Add(Id);
		}
	}
	TArray<FRoutineRow> Rows;
	for (const TSharedPtr<FJsonValue>& Value : ResidentRows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		const FRoutineRow& Row =
		    Rows.Add_GetRef(Value.IsValid() && Value->TryGetObject(Object) ? ReadRoutineRow(**Object) : FRoutineRow{});
		const FString Visit = FString::Printf(TEXT("@%d"), Row.Routine.ResidentId);
		// The first one counts, as in the validator
		if (Row.Routine.ResidentId >= 1 && !Row.Household.IsEmpty() && !Known.Homes.Contains(Visit))
		{
			Known.Homes.Add(Visit, Row.Household);
		}
	}

	TArray<FString> Warnings;
	if (Rows.IsEmpty())
	{
		Warnings.Add(TEXT("the files hold no rows"));
	}
	for (FRoutineRow& Row : Rows)
	{
		ResolvePlaces(Row, Known, Warnings);
		OutRoutines.Add(MoveTemp(Row.Routine));
	}
	const FMurimConfigValidationResult Checked = MurimResidentRoutineValidator::ValidateRoutines(OutRoutines, Clock);
	Warnings.Append(Checked.Warnings);
	if (!Warnings.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s': %d of %d residents have a day. %s"),
		       MurimDataFiles::PopulationFolder, OutRoutines.Num(), Rows.Num(), *FString::Join(Warnings, TEXT("; ")));
	}
	return Checked.bValid;
}
