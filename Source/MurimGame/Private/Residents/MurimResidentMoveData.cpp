#include "Residents/MurimResidentMoveData.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Residents/MurimResidentJson.h"

namespace
{
using MurimResidentJson::MostRows;
using MurimResidentJson::ReadNumber;
using MurimResidentJson::ReadString;
using MurimResidentJson::ReadWhole;

/** Pairs of shares in one flat list. Without the field the sole stays down throughout. */
bool ReadPlants(const FJsonObject& From, const TCHAR* Field, TArray<FMurimResidentPlant>& Out)
{
	if (!From.HasField(Field))
	{
		Out.Add({0.0, 1.0});
		return true;
	}
	const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
	if (!From.TryGetArrayField(Field, Values) || !Values || Values->Num() % 2 != 0 || Values->Num() > 32)
	{
		return false;
	}
	for (int32 Index = 0; Index < Values->Num(); Index += 2)
	{
		FMurimResidentPlant Plant;
		const TSharedPtr<FJsonValue>& Start = (*Values)[Index];
		const TSharedPtr<FJsonValue>& End = (*Values)[Index + 1];
		if (!Start.IsValid() || !End.IsValid() || Start->Type != EJson::Number || End->Type != EJson::Number ||
		    !Start->TryGetNumber(Plant.From01) || !End->TryGetNumber(Plant.To01))
		{
			return false;
		}
		Out.Add(Plant);
	}
	return true;
}

bool ReadCarry(const FJsonObject& From, FMurimResidentClipSpec& Out)
{
	if (!From.HasField(TEXT("carry")))
	{
		return true;
	}
	const TSharedPtr<FJsonObject>* Carry = nullptr;
	if (!From.TryGetObjectField(TEXT("carry"), Carry))
	{
		return false;
	}
	int32 Known = 0;
	for (int32 Index = 0; Index < static_cast<int32>(EMurimResidentCarrier::Count); ++Index)
	{
		const TCHAR* const Joint = MurimResidentMoves::JointOf(static_cast<EMurimResidentCarrier>(Index));
		if ((*Carry)->HasField(Joint))
		{
			FString Name;
			if (!ReadString(**Carry, Joint, Name) || !MurimResidentMoves::Parse(Name, Out.Carry[Index]))
			{
				return false;
			}
			++Known;
		}
	}
	return Known == (*Carry)->Values.Num();
}

bool IsStumble(EMurimResidentMove Move)
{
	return Move == EMurimResidentMove::StumbleF || Move == EMurimResidentMove::StumbleB ||
	       Move == EMurimResidentMove::StumbleL || Move == EMurimResidentMove::StumbleR;
}

/** True, false, or the part of the clip in which they are off the body. */
bool ReadAside(const FJsonObject& From, FMurimResidentClipSpec& Out)
{
	if (!From.HasField(TEXT("aside")))
	{
		return true;
	}
	if (From.TryGetField(TEXT("aside"))->Type == EJson::Boolean)
	{
		return From.TryGetBoolField(TEXT("aside"), Out.bAside);
	}
	TArray<FMurimResidentPlant> Part;
	if (!ReadPlants(From, TEXT("aside"), Part) || Part.Num() != 1)
	{
		return false;
	}
	Out.Aside = Part[0];
	return true;
}

bool ReadPair(const FJsonObject& From, const TCHAR* Field, double& First, double& Second)
{
	TArray<FMurimResidentPlant> Pair;
	if (!From.HasField(Field) || !ReadPlants(From, Field, Pair) || Pair.Num() != 1)
	{
		return false;
	}
	First = Pair[0].From01;
	Second = Pair[0].To01;
	return true;
}

bool ReadClip(const FJsonObject& From, FMurimResidentClipSpec& Out)
{
	Out.bLoop = MurimResidentMoves::IsLoop(Out.Move);
	const bool bGait = MurimResidentMoves::IsGait(Out.Move);
	const bool bRead = ReadWhole(From, TEXT("frames"), Out.Frames) &&
	                   (!bGait || ReadNumber(From, TEXT("cycleCm"), Out.CycleCm)) &&
	                   ReadPlants(From, TEXT("l"), Out.Plant[0]) && ReadPlants(From, TEXT("r"), Out.Plant[1]) &&
	                   ReadAside(From, Out) && ReadCarry(From, Out);
	if (IsStumble(Out.Move))
	{
		// The upper body only. The game catches it with steps of its own.
		Out.Plant[0] = Out.Plant[1] = {{0.0, 1.0}};
	}
	return bRead;
}

/** The name of the first move that cannot be read, or an empty text. */
FString ReadClips(const FJsonObject& Moves, TArray<FMurimResidentClipSpec>& Out)
{
	for (int32 Index = 0; Index < static_cast<int32>(EMurimResidentMove::Count); ++Index)
	{
		FMurimResidentClipSpec Clip;
		Clip.Move = static_cast<EMurimResidentMove>(Index);
		const TCHAR* const Name = MurimResidentMoves::NameOf(Clip.Move);
		const TSharedPtr<FJsonObject>* From = nullptr;
		if (!Moves.HasField(Name))
		{
			continue;
		}
		if (!Moves.TryGetObjectField(Name, From) || !ReadClip(**From, Clip))
		{
			return Name;
		}
		Out.Add(MoveTemp(Clip));
	}
	return Out.Num() == Moves.Values.Num() ? FString() : FString(TEXT("a move nobody knows"));
}

/** The first field about the person that cannot be read, or nullptr. */
const TCHAR* ReadBody(const FJsonObject& Row, FMurimResidentMoves& Out)
{
	if (!ReadWhole(Row, TEXT("id"), Out.Id))
	{
		return TEXT("id");
	}
	if (!ReadNumber(Row, TEXT("seatBackCm"), Out.SeatBackCm))
	{
		return TEXT("seatBackCm");
	}
	if (!ReadPair(Row, TEXT("feetCm"), Out.FeetCm[0], Out.FeetCm[1]))
	{
		return TEXT("feetCm");
	}
	if (!ReadPair(Row, TEXT("bedCm"), Out.BedAheadCm, Out.BedRightCm))
	{
		return TEXT("bedCm");
	}
	if (Row.HasField(TEXT("doze")) && !Row.TryGetBoolField(TEXT("doze"), Out.bDoze))
	{
		return TEXT("doze");
	}
	return Row.HasField(TEXT("right")) && !Row.TryGetBoolField(TEXT("right"), Out.bRightHand) ? TEXT("right") : nullptr;
}

FMurimResidentMoves ReadPerson(const FJsonObject& Row)
{
	FMurimResidentMoves Out;
	const TSharedPtr<FJsonObject>* Moves = nullptr;
	if (const TCHAR* const Fault = ReadBody(Row, Out))
	{
		Out.Unreadable = Fault;
	}
	else if (!Row.TryGetObjectField(TEXT("moves"), Moves) || (*Moves)->Values.Num() > MostRows)
	{
		Out.Unreadable = TEXT("moves");
	}
	else
	{
		Out.Unreadable = ReadClips(**Moves, Out.Clips);
	}
	return Out;
}

FString NameWithId(const TCHAR* Prefix, int32 Id, const TCHAR* Suffix)
{
	const TCHAR* const Key = FMurimResidentsConfig::KeyOf(Id);
	const FString Name = FString::Printf(TEXT("%s_SJ2_%02d_%s_%s"), Prefix, Id, Key, Suffix);
	return FString::Printf(TEXT("/Game/Characters/Residents/%s/%s.%s"), Key, *Name, *Name);
}
} // namespace

bool FMurimResidentMoveData::Load(FMurimResidentMovesConfig& OutConfig, const FString& OverrideFullPath)
{
	const TCHAR* const File = MurimDataFiles::ResidentMoves;
	OutConfig = FMurimResidentMovesConfig{};
	const FString Path =
	    OverrideFullPath.IsEmpty() ? UMurimConfigFileLoader::ResolveDataFilePath(File) : OverrideFullPath;
	TSharedPtr<FJsonObject> Root;
	FString Fault;
	FMurimResidentMovesConfig Parsed;
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (UMurimConfigFileLoader::LoadBoundedJsonFromDisk(Path, File, Root, Fault) &&
	    (!ReadWhole(*Root, TEXT("schemaVersion"), Parsed.SchemaVersion) ||
	     !Root->TryGetArrayField(TEXT("people"), Rows) || !Rows || Rows->Num() > MostRows))
	{
		Fault = TEXT("invalid or missing schemaVersion or people");
	}
	if (!Rows || !Fault.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s' failed validation (%s); residents only stand and walk."), File,
		       *Fault);
		return false;
	}
	for (const TSharedPtr<FJsonValue>& Row : *Rows)
	{
		const TSharedPtr<FJsonObject>* Object = nullptr;
		FMurimResidentMoves& Person = Parsed.People.AddDefaulted_GetRef();
		if (Row.IsValid() && Row->TryGetObject(Object))
		{
			Person = ReadPerson(**Object);
		}
		else
		{
			Person.Unreadable = TEXT("row");
		}
	}
	const FMurimConfigValidationResult Checked = MurimResidentMoves::Validate(Parsed);
	if (!Checked.Warnings.IsEmpty())
	{
		UE_LOG(LogMurimGame, Warning, TEXT("Config '%s': moves of %d people are usable. Left out: %s"), File,
		       Parsed.People.Num(), *FString::Join(Checked.Warnings, TEXT("; ")));
	}
	OutConfig = MoveTemp(Parsed);
	return Checked.bValid;
}

FMurimResidentClipSpec FMurimResidentMoveData::DeliveredWalk()
{
	FMurimResidentClipSpec Out; // As pose_clips.py walk() plants them
	Out.Move = EMurimResidentMove::Walk;
	Out.Frames = 34;
	Out.bLoop = true;
	Out.Plant[0].Add({0.0, 0.6});
	Out.Plant[1].Add({0.5, 1.1});
	return Out;
}

FString FMurimResidentMoveData::ClipPath(int32 Id, EMurimResidentMove Move)
{
	return NameWithId(TEXT("A"), Id, MurimResidentMoves::NameOf(Move));
}

FString FMurimResidentMoveData::ThingPath(int32 Id, EMurimResidentThing Thing)
{
	const TCHAR* const Name = MurimResidentMoves::NameOf(Thing);
	return Thing >= EMurimResidentThing::Left
	           ? NameWithId(TEXT("SM"), Id, Name)
	           : FString::Printf(TEXT("/Game/Characters/Residents/Shared/SM_SJ2_%s.SM_SJ2_%s"), Name, Name);
}
