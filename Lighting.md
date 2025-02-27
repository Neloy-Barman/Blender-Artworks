# Lighting

## Base Area Light
* An area light opposed to the camera makes the scene look better.
* Move the **Area** light to up. Then rotate on the **X-axis: -45''** and **Z-axis:45''**. Now the light will be perfectly opposite of the camera.  
* Change the **Color** and increase the **Power** of the light to satisfaction.
* Increase the **Size** of the light area light to get a proper scattering of the lights. Also change the **Shape** to get which in which shape you want the scattering.  

## World Light
* Go to **World Properties**.
* There you can set the **Color** of the **Background**.
* Also you can change the **Strength**. But better is set at **Default** value.
* In the **Volume**, we can do some fog effects in the scene by changing it to **Volume Scatter**. But it's better to do this using a **Cube**, because we have a better control over density.    
* Shadow is equally important as light. 


## HDRI textures as the Base model light
### Addition of Textures
* Go to **World Properties** from right panel.
* Click on **Color** dropdown and select **Environment Texture**.
* Click on **Open** and select the texture file from explorer.
* Now if you go to camera view with **Rendered** view, you can see the texture there.
### Removing image from viewport
* The HDRI image will be in the background & it's a bit distracting.
* Go to **Render Properties** from the right panel, go to **Film** and enable **Transparent**.
* In this way, the lighting will be the same, but we just can't see the image in the viewport. 
### Light Strength
* From **Alpha**, we can change the **Strength** value to make our base model light darker or brighter.    


## Different Kinds of Lighting
* **Rim Light**: - The rim lights are the lights coming from the back shining onto the object. These really help to pop the objects out of the background. They help to show the objects shape better. We can use **Area Light** as these.  
