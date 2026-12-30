#pragma once

#include "CoreMinimal.h"
#include "MurimResidentMoveTypes.h"

/** Reads Content/Data/ResidentMoves.json by the rules of the other files, and knows where clips and things lie. */
struct MURIMGAME_API FMurimResidentMoveData
{
	/**
	 * False when the file as a whole is no good or missing: everybody then has the stance and the walk only. A fault in
	 * one row leaves out that person's moves, one in a clip that clip. One warning says who and why.
	 */
	static bool Load(FMurimResidentMovesConfig& OutConfig, const FString& OverrideFullPath = FString());

	/** What is known of the delivered walk without the file. */
	static FMurimResidentClipSpec DeliveredWalk();
	static FString ClipPath(int32 Id, EMurimResidentMove Move);
	/** Own things lie with their person, the others in the shared folder. */
	static FString ThingPath(int32 Id, EMurimResidentThing Thing);
};
