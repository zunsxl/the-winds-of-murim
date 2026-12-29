#pragma once

#include "CoreMinimal.h"

class UPrimitiveComponent;

/** What a placed piece of the city means to a body and a lens. */
enum class EMurimHeroSurface : uint8
{
	Structure, // Walls, floors, roofs, paving, stairs, banks, bridges, rock. Blocks both
	Door,      // A working leaf
	Furniture, // Stools, chests, stock, street dressing and standing residents. The hero steers round it and never climbs it
	Foliage,   // Plants. The lens passes through
	Other      // Anything unknown is treated as Structure
};

/** Sorts components by the folder of their mesh, so no map has to be edited or tagged. Game thread only. */
struct MURIMGAME_API FMurimHeroSurface
{
	static EMurimHeroSurface Classify(const UPrimitiveComponent* Component);
};
